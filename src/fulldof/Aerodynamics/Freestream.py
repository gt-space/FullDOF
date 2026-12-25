import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)


class Freestream(Component):
    """Mach number and the angles between the body and the way it flies, in radians.

    The velocity is through the air, in body axes. The body axis is a unit vector toward the nose."""

    def __init__(
        self,
        name: str,
        network: Network,
        body_axis: State,
        velocity_body: StateArray[3],
        airspeed: State,
        speed_of_sound: State,
        mach_number: State = None,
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

        self.angle_of_attack.value = np.arctan2(vz, vx)
        self.sideslip_angle.value = np.arctan2(vy, np.hypot(vx, vz))

        # Angle from the body axis, whichever way that points in the body frame
        axis = self.body_axis.value
        along = vx * axis[0] + vy * axis[1] + vz * axis[2]
        across = np.linalg.norm(np.array([vx, vy, vz]) - along * axis)
        self.total_angle_of_attack.value = np.arctan2(across, along)
