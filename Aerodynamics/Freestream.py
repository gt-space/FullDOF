import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)


class Freestream(Component):

    def __init__(
        self,
        name: str,
        network: Network,
        velocity_body: StateArray,
        airspeed: State,
        angle_of_attack: State = None,
        sideslip_angle: State = None,
        total_angle_of_attack: State = None,
    ):
        self.setup()

    def evaluate_states(self):

        # Body +X is the roll axis; the pitch plane is X-Z.
        u, v, w = self.velocity_body.value

        if self.airspeed.value < 1e-6:
            self.angle_of_attack.value = 0.0
            self.sideslip_angle.value = 0.0
            self.total_angle_of_attack.value = 0.0
            return

        self.angle_of_attack.value = np.arctan2(w, u)
        self.sideslip_angle.value = np.arctan2(v, np.hypot(u, w))
        self.total_angle_of_attack.value = np.arctan2(np.hypot(v, w), u)
