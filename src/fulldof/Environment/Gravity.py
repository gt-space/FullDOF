import numpy as np
from fullflow import (
    Component,
    Network,
    StateArray,
)


class Gravity(Component):
    """The pull of the Earth on a body, with its bulge (J2).

    acceleration    in launch axes
    force           in body axes. It acts at the center of gravity.

    This is only from the mass of the Earth. What comes from the Earth turning is in Coriolis."""

    def __init__(
        self,
        name: str,
        network: Network,
        earth: Component,
        body: Component,
        acceleration: StateArray[3] = None,
        force: StateArray[3] = None,
    ):
        self.setup()

    def evaluate_states(self):

        earth = self.earth
        body = self.body
        launch_to_earth = earth.launch_to_earth.value

        # From the center of the Earth, in Earth axes
        position = earth.site.value + launch_to_earth @ body.center_of_gravity_position.value
        x, y, z = position
        r = np.sqrt(position @ position)

        bulge = 1.5 * earth.J2.value * (earth.radius.value / r)**2
        tilt = 5.0 * (z / r)**2

        acceleration = -earth.gravitational_parameter.value / r**3 * np.array([
            x * (1.0 + bulge * (1.0 - tilt)),
            y * (1.0 + bulge * (1.0 - tilt)),
            z * (1.0 + bulge * (3.0 - tilt)),
        ])

        self.acceleration.value = launch_to_earth.T @ acceleration
        self.force.value = body.inertia.mass.value * body.body_to_launch.value.T @ self.acceleration.value
