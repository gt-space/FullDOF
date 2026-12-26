import numpy as np
from fullflow import (
    Component,
    Network,
    StateArray,
)

from .Frames import quaternion_to_rotation_matrix


class Orientation(Component):
    """Matrix from body axes to launch axes, from the quaternion."""

    def __init__(
        self,
        name: str,
        network: Network,
        quaternion: StateArray[4],
        rotation: StateArray[3, 3] = None,
    ):
        self.setup()

    def evaluate_states(self):
        self.rotation.value = quaternion_to_rotation_matrix(self.quaternion.value)


class Kinematics(Component):
    """Integrates the position and the attitude.

    position            of the reference point, in launch axes
    quaternion          from body axes to launch axes, scalar first
    velocity_launch     of the reference point, in launch axes
    angular_velocity    in body axes [rad/s]

    The position and quaternion need a value to start from."""

    def __init__(
        self,
        name: str,
        network: Network,
        position: StateArray[3],
        quaternion: StateArray[4],
        velocity_launch: StateArray[3],
        angular_velocity: StateArray[3],
        quaternion_rate: StateArray[4] = None,
    ):
        self.setup()

    def evaluate_states(self):

        q0, q1, q2, q3 = self.quaternion.value
        wx, wy, wz = self.angular_velocity.value

        self.quaternion_rate.value = 0.5 * np.array([
            -q1*wx - q2*wy - q3*wz,
             q0*wx + q2*wz - q3*wy,
             q0*wy + q3*wx - q1*wz,
             q0*wz + q1*wy - q2*wx,
        ])

    @property
    def dynamics(self):

        return (
            [(self.position[i], self.velocity_launch[i]) for i in range(3)]
            + [(self.quaternion[i], self.quaternion_rate[i]) for i in range(4)]
        )
