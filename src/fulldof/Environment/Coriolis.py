import numpy as np
from fullflow import (
    Component,
    Network,
    StateArray,
)


class Coriolis(Component):
    """What a body feels because the launch frame turns with a planet: Coriolis and centrifugal.

    force       acts at the center of gravity, in body axes [N]
    moment      about the center of gravity, in body axes [N m]

    Both are zero when the rotation rate of the planet is zero."""

    def __init__(
        self,
        name: str,
        network: Network,
        planet: Component,
        body: Component,
        force: StateArray[3] = None,
        moment: StateArray[3] = None,
    ):
        self.setup()

    def evaluate_states(self):

        body = self.body
        planet = self.planet
        to_body = body.body_to_launch.value.T

        # In launch axes, with the position from the center of the planet
        Omega = planet.angular_velocity.value
        position = planet.launch_to_planet.value.T @ planet.site.value + body.center_of_gravity_position.value
        momentum = body.integrated.value[:3]

        centrifugal = -body.inertia.mass.value * np.cross(Omega, np.cross(Omega, position))
        self.force.value = to_body @ (centrifugal - 2.0 * np.cross(Omega, momentum))

        # In body axes. S is the sum of mass times position times position, over the body
        Omega = to_body @ Omega
        I = body.inertia.inertia.value
        S = 0.5 * np.trace(I) * np.eye(3) - I
        self.moment.value = np.cross(2.0 * body.angular_velocity.value + Omega, S @ Omega)
