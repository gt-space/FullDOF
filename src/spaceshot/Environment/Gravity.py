import numpy as np
from fullflow import (
    Component,
    Network,
    StateArray,
)


class Gravity(Component):
    """Acceleration from gravity at a point, in launch axes, with the bulge of the Earth (J2).

    This is what a weight on the ground feels, so it has the centrifugal part of the Earth turning."""

    def __init__(
        self,
        name: str,
        network: Network,
        earth: Component,
        position: StateArray[3],
        gravity: StateArray[3] = None,
    ):
        self.setup()

    def evaluate_states(self):

        earth = self.earth
        launch_to_earth = earth.launch_to_earth.value

        # From the center of the Earth, in Earth axes
        position = earth.site.value + launch_to_earth @ self.position.value
        x, y, z = position
        r = np.sqrt(position @ position)
        q = 1.5 * earth.J2.value * (earth.radius.value / r)**2
        t = 5.0 * (z / r)**2

        gravitation = -earth.gravitational_parameter.value / r**3 * np.array([
            x * (1.0 + q * (1.0 - t)),
            y * (1.0 + q * (1.0 - t)),
            z * (1.0 + q * (3.0 - t)),
        ])
        centrifugal = earth.rotation_rate.value**2 * np.array([x, y, 0.0])

        self.gravity.value = launch_to_earth.T @ (gravitation + centrifugal)
