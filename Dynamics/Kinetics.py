import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)

class Kinetics(Component):
    """Momentum/angular momentum to velocity and angular velocity conversion.

    Momenta are in body axes, about the body origin, relative to the inertial
    frame.

    Accelerations come from the momentum rates, not from differencing
    velocities: differentiating P = m v + w x h + J and H = h x v + I w in
    body axes gives

        A [dv/dt; dw/dt] = [dP/dt - (dm/dt) v - w x dh/dt - dJ/dt;
                            dH/dt - dh/dt x v - (dI/dt) w]

    with the same matrix A as the velocity solve. dm/dt is exact (minus the
    port flows). dh/dt and dI/dt are differenced over the step; they are small
    corrections, held at their last values when the solver re-solves with
    dt = 0. dJ/dt (unsteady internal flow) is neglected.
    """
    def __init__(
        self,
        name: str,
        network: Network,
        mass: State,
        first_moment: State | StateArray,
        inertia: State,
        linear_momentum: StateArray,
        angular_momentum: StateArray,
        force: StateArray,
        moment: StateArray,
        velocity: StateArray,
        angular_velocity: StateArray,
        acceleration: StateArray,
        angular_acceleration: StateArray,
        ports: list,
    ):
        self.setup()

        self.ports = ports

        self.linear_rate = StateArray.full((3,), 0.0)
        self.angular_rate = StateArray.full((3,), 0.0)

    @property
    def ignored_export_attributes(self):
        return {"ports"}

    def evaluate_states(self):

        m = float(self.mass.value)
        h = np.asarray(self.first_moment.value)
        I = np.asarray(self.inertia.value)

        P = self.linear_momentum.value
        H = self.angular_momentum.value
        L = np.zeros(3)
        mass_outflow = 0.0

        for flow, position, *moving in self.ports:
            r = np.asarray(position.value if hasattr(position, "value") else position, dtype=float)
            L += float(flow.value) * r
            mass_outflow += float(flow.value)

        # dh/dt and dI/dt need a step to difference over. When the solver
        # re-solves with dt = 0 (initialization and discrete events), reuse the
        # last differenced values. L is exact either way and must stay in J:
        # dropping it leaves an unbalanced m_dot r x v term in the moment.
        if self.dt > 0:
            self._h_dot = (h - np.asarray(self.first_moment.previous)) / self.dt
            self._I_dot = (I - np.asarray(self.inertia.previous)) / self.dt

        h_dot = getattr(self, "_h_dot", np.zeros(3))
        I_dot = getattr(self, "_I_dot", np.zeros((3, 3)))
        J = h_dot + L

        # Internal angular momentum is not yet modeled.
        K = np.zeros(3)

        hx = np.array([
            [0.0, -h[2], h[1]],
            [h[2], 0.0, -h[0]],
            [-h[1], h[0], 0.0],
        ])

        A = np.block([
            [m * np.eye(3), -hx],
            [hx, I],
        ])

        v, omega = np.split(np.linalg.solve(A, np.r_[P - J, H - K]), 2)

        self.velocity.value = v
        self.angular_velocity.value = omega

        linear_flux = np.zeros(3)
        angular_flux = np.zeros(3)

        for flow, position, *moving in self.ports:

            mu = float(flow.value)
            r = np.asarray(
                position.value if hasattr(position, "value") else position,
                dtype=float,
            )

            u = np.asarray(moving[0].value) if moving else np.zeros(3)

            outlet_velocity = v + np.cross(omega, r) + u

            linear_flux += mu * outlet_velocity
            angular_flux += mu * np.cross(r, outlet_velocity)

        self.linear_rate.value = (
            self.force.value
            - np.cross(omega, P)
            - linear_flux
        )

        self.angular_rate.value = (
            self.moment.value
            - np.cross(omega, H)
            - np.cross(v, P)
            - angular_flux
        )

        # ---- Accelerations From the Momentum Rates ---- #
        P_dot = np.asarray(self.linear_rate.value, dtype=float)
        H_dot = np.asarray(self.angular_rate.value, dtype=float)
        m_dot = -mass_outflow

        v_dot, omega_dot = np.split(
            np.linalg.solve(
                A,
                np.r_[
                    P_dot - m_dot * v - np.cross(omega, h_dot),
                    H_dot - np.cross(h_dot, v) - I_dot @ omega,
                ],
            ),
            2,
        )

        # Inertial acceleration of the body origin, in body axes.
        self.acceleration.value = v_dot + np.cross(omega, v)
        self.angular_acceleration.value = omega_dot

    @property
    def dynamics(self):

        return (
            [(self.linear_momentum[i], self.linear_rate[i]) for i in range(3)]
            + 
            [(self.angular_momentum[i], self.angular_rate[i]) for i in range(3)]
        )
