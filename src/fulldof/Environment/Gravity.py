import numpy as np
from fullflow import (
    Component,
    Network,
    StateArray,
)


class Gravity(Component):
    """The pull of a planet on a body, which acts at its center of gravity.

    acceleration    in launch axes [m/s^2]
    force           in body axes [N]

    This is only from the mass of the planet. What comes from the planet turning is in Coriolis."""

    def __init__(
        self,
        name: str,
        network: Network,
        planet: Component,
        body: Component,
        acceleration: StateArray[3] = None,
        force: StateArray[3] = None,
    ):
        self.setup()

    def evaluate_states(self):

        planet = self.planet
        to_planet = planet.launch_to_planet.value

        # From the center of the planet, in planet axes
        position = planet.site.value + to_planet @ self.body.center_of_gravity_position.value
        x, y, z = position
        r = np.sqrt(position @ position)

        bulge = 1.5 * planet.J2.value * (planet.radius.value / r)**2
        tilt = 5.0 * (z / r)**2

        acceleration = -planet.gravitational_parameter.value / r**3 * np.array([
            x * (1.0 + bulge * (1.0 - tilt)),
            y * (1.0 + bulge * (1.0 - tilt)),
            z * (1.0 + bulge * (3.0 - tilt)),
        ])

        self.acceleration.value = to_planet.T @ acceleration
        self.force.value = self.body.inertia.mass.value * self.body.body_to_launch.value.T @ self.acceleration.value
