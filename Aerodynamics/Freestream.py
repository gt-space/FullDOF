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
        speed_of_sound: State,
        mach_number: State,
        angle_of_attack: State = None,
        sideslip_angle: State = None,
        total_angle_of_attack: State = None,
    ):
        self.setup()

    def evaluate_states(self):

        vx, vy, vz = self.velocity_body.value
        speed = self.airspeed.value

        self.mach_number.value = speed / self.speed_of_sound.value

        if speed < 1e-6:
            self.angle_of_attack.value = 0.0
            self.sideslip_angle.value = 0.0
            self.total_angle_of_attack.value = 0.0
            return

        self.angle_of_attack.value = np.arctan2(vy, vz)
        self.sideslip_angle.value = np.arctan2(vx, np.hypot(vy, vz))
        self.total_angle_of_attack.value = np.arctan2(np.hypot(vx, vy), vz)
