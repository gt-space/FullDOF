import numpy as np
from fullflow import (
    Component,
    Network,
    StateArray,
)


class Coriolis(Component):
    """What a body feels because the launch frame turns with the Earth: Coriolis and centrifugal.

    force       in body axes. It acts at the center of gravity.
    moment      about the center of gravity, in body axes"""

    def __init__(
        self,
        name: str,
        network: Network,
        earth: Component,
        body: Component,
        force: StateArray[3] = None,
        moment: StateArray[3] = None,
    ):
        self.setup()

    def evaluate_states(self):

        body = self.body
        earth = self.earth
        launch_to_body = body.body_to_launch.value.T

        # In launch axes, with the position from the center of the Earth
        Omega = earth.angular_velocity.value
        position = earth.launch_to_earth.value.T @ earth.site.value + body.center_of_gravity_position.value
        momentum = body.integrated.value[:3]

        centrifugal = -body.inertia.mass.value * np.cross(Omega, np.cross(Omega, position))
        self.force.value = launch_to_body @ (centrifugal - 2.0 * np.cross(Omega, momentum))

        # In body axes. S is the sum of mass times position times position, over the body
        Omega = launch_to_body @ Omega
        I = body.inertia.inertia.value
        S = 0.5 * np.trace(I) * np.eye(3) - I
        self.moment.value = np.cross(2.0 * body.angular_velocity.value + Omega, S @ Omega)
