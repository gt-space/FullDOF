import numpy as np
from fullflow import (
    Component,
    Network,
    StateArray,
)

from .Frames import cross


class Coriolis(Component):
    """What a body feels when it moves in a launch frame that turns with the Earth.

    earth_rate      in launch axes [rad/s]
    rotation        matrix from body axes to launch axes
    first_moment    mass times how far the center of gravity is from the reference point
    inertia         about the reference point

    The rest is in body axes, and the moment is about the reference point. The centrifugal force is
    part of gravity, so it is not in this one."""

    def __init__(
        self,
        name: str,
        network: Network,
        earth_rate: StateArray[3],
        rotation: StateArray[3, 3],
        linear_momentum: StateArray[3],
        first_moment: StateArray[3],
        inertia: StateArray[3, 3],
        velocity: StateArray[3],
        angular_velocity: StateArray[3],
        force: StateArray[3] = None,
        moment: StateArray[3] = None,
    ):
        self.setup()

    def evaluate_states(self):

        Omega = self.rotation.value.T @ self.earth_rate.value
        P = self.linear_momentum.value
        h = self.first_moment.value
        I = self.inertia.value
        v = self.velocity.value
        omega = self.angular_velocity.value

        self.force.value = -2.0 * cross(Omega, P)
        self.moment.value = (
            2.0 * cross(I @ Omega, omega)
            - np.trace(I) * cross(Omega, omega)
            - 2.0 * cross(h, cross(Omega, v))
        )
