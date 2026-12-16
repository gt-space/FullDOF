import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)

from .Frames import cross


class Velocity(Component):
    """Velocity and angular velocity from momentum."""
    def __init__(
        self,
        name: str,
        network: Network,
        mass: State,
        first_moment: StateArray,
        inertia: State,
        linear_momentum: StateArray,
        angular_momentum: StateArray,
        velocity: StateArray,
        angular_velocity: StateArray,
        ports: list,
    ):
        self.setup()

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

        v, omega = np.split(np.linalg.solve(A, np.r_[P - J, H - K]), 2)

        self.velocity.value = v
        self.angular_velocity.value = omega


class Kinetics(Component):
    """Momentum rates from the applied loads."""
    def __init__(
        self,
        name: str,
        network: Network,
        linear_momentum: StateArray,
        angular_momentum: StateArray,
        force: StateArray,
        moment: StateArray,
        velocity: StateArray,
        angular_velocity: StateArray,
        ports: list,
        linear_rate: StateArray,
        angular_rate: StateArray,
    ):
        self.setup()

    @property
    def ignored_export_attributes(self):
        return {"ports"}

    def evaluate_states(self):

        P = self.linear_momentum.value
        H = self.angular_momentum.value
        v = self.velocity.value
        omega = self.angular_velocity.value

        linear_flux = np.zeros(3)
        angular_flux = np.zeros(3)

        for flow, position, *moving in self.ports.value:

            mu = float(flow.value)
            r = np.asarray(
                position.value if hasattr(position, "value") else position,
                dtype=float,
            )

            u = np.asarray(moving[0].value) if moving else np.zeros(3)

            outlet_velocity = v + cross(omega, r) + u

            linear_flux += mu * outlet_velocity
            angular_flux += mu * cross(r, outlet_velocity)

        self.linear_rate.value = (
            self.force.value
            - cross(omega, P)
            - linear_flux
        )

        self.angular_rate.value = (
            self.moment.value
            - cross(omega, H)
            - cross(v, P)
            - angular_flux
        )

    @property
    def dynamics(self):

        return (
            [(self.linear_momentum[i], self.linear_rate[i]) for i in range(3)]
            + 
            [(self.angular_momentum[i], self.angular_rate[i]) for i in range(3)]
        )
