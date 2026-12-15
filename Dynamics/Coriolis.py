import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)


class Coriolis(Component):

    def __init__(
        self,
        name: str,
        network: Network,
        earth_rate: State,
        rotation: State,
        linear_momentum: StateArray,
        first_moment: StateArray,
        inertia: State,
        velocity: StateArray,
        angular_velocity: StateArray,
        force: StateArray,
        moment: StateArray,
    ):
        self.setup()

    def evaluate_states(self):
        Omega = self.rotation.value.T @ self.earth_rate.value
        P = self.linear_momentum.value
        h = self.first_moment.value
        I = self.inertia.value
        v = self.velocity.value
        omega = self.angular_velocity.value

        self.force.value = -2.0 * np.cross(Omega, P)
        self.moment.value = (
            2.0 * np.cross(I @ Omega, omega)
            - np.trace(I) * np.cross(Omega, omega)
            - 2.0 * np.cross(h, np.cross(Omega, v))
        )
