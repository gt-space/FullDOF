import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)

class Kinetics(Component):
    """Momentum/angular momentum to velocity and angular velocity conversion."""
    def __init__(
        self,
        name: str,
        network: Network,
        mass: State,
        first_moment: StateArray,
        inertia: State,
        linear_momentum: StateArray,
        angular_momentum: StateArray,
        force: StateArray,
        moment: StateArray,
        velocity: StateArray,
        angular_velocity: StateArray,
        ports: list,
        linear_rate: StateArray,
        angular_rate: StateArray,
        constraints: State = None,
        reaction_force: StateArray = None,
        reaction_moment: StateArray = None,
    ):
        self.setup()

    def set_transient_context(self, *, dt: float):
        self._dt = dt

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

        for flow, position, *moving in self.ports.value:
            r = np.asarray(position.value if hasattr(position, "value") else position, dtype=float)
            L += float(flow.value) * r


        J = self.first_moment.derivative.value + L

        # TODO(saaketh, 2027-01-15, !low): Add support for internal angular momentum / slosh (K).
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

        momentum = np.r_[P, H]
        internal = np.r_[J, K]
        locked = (
            np.asarray(self.constraints.value, dtype=bool)
            if self.constraints.is_assigned else np.zeros(6, dtype=bool)
        )
        free = ~locked

        if locked.any():
            motion = np.zeros(6)
            if free.any():
                motion[free] = np.linalg.solve(
                    A[np.ix_(free, free)], (momentum - internal)[free],
                )
        else:
            motion = np.linalg.solve(A, momentum - internal)

        v, omega = np.split(motion, 2)

        self.velocity.value = v
        self.angular_velocity.value = omega

        linear_flux = np.zeros(3)
        angular_flux = np.zeros(3)

        for flow, position, *moving in self.ports.value:

            mu = float(flow.value)
            r = np.asarray(
                position.value if hasattr(position, "value") else position,
                dtype=float,
            )

            u = np.asarray(moving[0].value) if moving else np.zeros(3)

            outlet_velocity = v + np.cross(omega, r) + u

            linear_flux += mu * outlet_velocity
            angular_flux += mu * np.cross(r, outlet_velocity)

        rate = np.r_[
            self.force.value - np.cross(omega, P) - linear_flux,
            self.moment.value - np.cross(omega, H) - np.cross(v, P) - angular_flux,
        ]
        reaction = np.zeros(6)

        if locked.any():
            dt = getattr(self, "_dt", 0.0)
            if dt > 0.0:
                previous = np.r_[self.linear_momentum.previous, self.angular_momentum.previous]
                target = A @ motion + internal
                constrained_rate = (target - previous) / dt
            else:
                # Instantaneous estimate with frozen mass properties.
                constrained_rate = np.zeros(6)
                if free.any():
                    constrained_rate = A[:, free] @ np.linalg.solve(
                        A[np.ix_(free, free)], rate[free],
                    )

            reaction[locked] = constrained_rate[locked] - rate[locked]

        if isinstance(self.reaction_force, StateArray):
            self.reaction_force.value = reaction[:3]
        if isinstance(self.reaction_moment, StateArray):
            self.reaction_moment.value = reaction[3:]

        self.linear_rate.value = rate[:3] + reaction[:3]
        self.angular_rate.value = rate[3:] + reaction[3:]

    @property
    def dynamics(self):

        return (
            [(self.linear_momentum[i], self.linear_rate[i]) for i in range(3)]
            + 
            [(self.angular_momentum[i], self.angular_rate[i]) for i in range(3)]
        )
