import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)


class StationAirflow(Component):
    """Airflow across the body at each station, and its angle from the body axis.

    Rotation adds omega x r, so the nose and tail of a pitching vehicle see different airflow. The
    stations are measured from the same point that the velocity is for."""

    def __init__(
        self,
        name: str,
        network: Network,
        station_position: State,
        body_axis: State,
        velocity_body: StateArray[3],
        angular_velocity: StateArray[3],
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
