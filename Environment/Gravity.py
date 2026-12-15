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
    gravitation,
    centrifugal,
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
        self.gravity.value = ROTATION_LAUNCH_TO_ECEF.T @ (
            gravitation(position) + centrifugal(position)
        )


Gravity = Gravity("Gravity", Vehicle, position_ecef=POSITION_ECEF, gravity=GRAVITY)
