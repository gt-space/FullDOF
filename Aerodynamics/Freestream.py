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
        body_axis: State,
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

        self.angle_of_attack.value = np.arctan2(vz, vx)
        self.sideslip_angle.value = np.arctan2(vy, np.hypot(vx, vz))

        # Angle from the body axis, whichever way that points in the body frame
        axis = self.body_axis.value
        along = vx * axis[0] + vy * axis[1] + vz * axis[2]
        across = np.linalg.norm(np.array([vx, vy, vz]) - along * axis)
        self.total_angle_of_attack.value = np.arctan2(across, along)







class StationAirflow(Component):
    """Airflow across the body at each station, and its angle from the body axis.

    Rotation adds omega x r, so the nose and tail of a pitching vehicle see different airflow."""

    def __init__(
        self,
        name: str,
        network: Network,
        station_position: State,
        body_axis: State,
        velocity_body: StateArray,
        angular_velocity: StateArray,
        crossflow_velocity: State = None,
        angle_of_attack: State = None,
    ):
        self.setup()

    def evaluate_states(self):

        axis = self.body_axis.value
        velocity = self.velocity_body.value + np.cross(self.angular_velocity.value, self.station_position.value)

        along = velocity @ axis
        across = velocity - np.outer(along, axis)

        self.crossflow_velocity.value = across
        self.angle_of_attack.value = np.arctan2(np.linalg.norm(across, axis=1), along)
