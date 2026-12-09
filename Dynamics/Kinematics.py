import numpy as np
from fullflow import (
    Component,
    Network,
    StateArray,
)


class Kinematics(Component):
    
    def __init__(
        self,
        name: str,
        network: Network,
        position: StateArray,
        quaternion: StateArray,
        velocity_inertial: StateArray,
        angular_velocity: StateArray,
        quaternion_rate: StateArray,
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
            [(self.position[i], self.velocity_inertial[i])
             for i in range(3)]
            + [(self.quaternion[i], self.quaternion_rate[i])
               for i in range(4)]
        )
