import numpy as np
from fullflow import (
    Component,
    Network,
    StateArray,
)

from Vehicle import (
    Vehicle,
    POSITION_ECEF,
    GRAVITY,
)
from .Earth import (
    ROTATION_LAUNCH_TO_ECEF,
    SEMI_MAJOR_AXIS,
    GRAVITATIONAL_PARAMETER,
    J2,
    EARTH_RATE,
)


class Gravity(Component):

    def __init__(
        self,
        name: str,
        network: Network,
        position_ecef: StateArray,
        gravity: StateArray,
    ):
        self.setup()

    def evaluate_states(self):
        position = self.position_ecef.value
        x, y, z = position
        r = np.linalg.norm(position)
        q = 1.5 * J2 * (SEMI_MAJOR_AXIS / r)**2
        t = 5.0 * (z / r)**2

        gravitation = -GRAVITATIONAL_PARAMETER / r**3 * np.array([
            x * (1.0 + q * (1.0 - t)),
            y * (1.0 + q * (1.0 - t)),
            z * (1.0 + q * (3.0 - t)),
        ])
        centrifugal = EARTH_RATE**2 * np.array([x, y, 0.0])

        self.gravity.value = ROTATION_LAUNCH_TO_ECEF.T @ (gravitation + centrifugal)


Gravity = Gravity(
    "Gravity",
    Vehicle,
    position_ecef=POSITION_ECEF,
    gravity=GRAVITY,
)
