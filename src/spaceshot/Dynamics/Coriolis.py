import numpy as np
from fullflow import (
    Component,
    Network,
    StateArray,
)


class Coriolis(Component):
    """What a body feels when it moves in a launch frame that turns with the Earth.

    earth_rate  in launch axes [rad/s]
    force       in body axes. It acts at the center of gravity.
    moment      about the center of gravity, in body axes

    The centrifugal force on it is part of its gravity, so it is not in this force."""

    def __init__(
        self,
        name: str,
        network: Network,
        body: Component,
        earth_rate: StateArray[3],
        force: StateArray[3] = None,
        moment: StateArray[3] = None,
    ):
        self.setup()

    def evaluate_states(self):

        launch_to_body = self.body.body_to_launch.value.T
        Omega = launch_to_body @ self.earth_rate.value
        momentum = launch_to_body @ (self.body.integrated.value[:3] + self.body.absorbed.value[:3])

        self.force.value = -2.0 * np.cross(Omega, momentum)

        # S is the sum of mass times position times position, over the body
        I = self.body.inertia.inertia.value
        S = 0.5 * np.trace(I) * np.eye(3) - I
        self.moment.value = np.cross(2.0 * self.body.angular_velocity.value + Omega, S @ Omega)
