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
    frame. While `held` is 1 the support provides whatever reactions keep the
    momenta constant, so a vehicle that starts turning with the Earth keeps
    turning with it.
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
        held: State,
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

        for flow, position, *moving in self.ports:
            r = np.asarray(position.value if hasattr(position, "value") else position, dtype=float)
            L += float(flow.value) * r


        J = (
            (h - self.first_moment.previous) / self.dt + L
            if self.dt > 0
            else np.zeros(3)
        )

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

        free = 1.0 - float(self.held.value)

        self.linear_rate.value = free * (
            self.force.value
            - np.cross(omega, P)
            - linear_flux
        )

        self.angular_rate.value = free * (
            self.moment.value
            - np.cross(omega, H)
            - np.cross(v, P)
            - angular_flux
        )

    @property
    def dynamics(self):

        return (
            [(self.linear_momentum[i], self.linear_rate[i]) for i in range(3)]
            + 
            [(self.angular_momentum[i], self.angular_rate[i]) for i in range(3)]
        )
