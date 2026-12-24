import numpy as np

from .Frames import quaternion_rate, quaternion_to_matrix


class Kinematics:
    """Where a Body is and which way it points."""

    def evaluate_kinematics(self):

        R = quaternion_to_matrix(self.attitude.value)

        self.body_to_launch.value = R
        self.velocity_body.value = R.T @ self.velocity.value
        self.center_of_gravity_position.value = self.position.value + R @ self.inertia.center_of_gravity.value


    def placement(self, position, attitude):
        """Position of the center of gravity in the launch frame, and the attitude."""

        R = quaternion_to_matrix(attitude)

        return np.concatenate((position + R @ self.inertia.center_of_gravity.value, attitude))


    def placement_rate(self):
        """How fast the placement changes."""

        R = self.body_to_launch.value
        v = self.velocity_body.value
        omega = self.angular_velocity.value
        c = self.inertia.center_of_gravity.value

        return np.concatenate((
            R @ (v + np.cross(omega, c) + self.center_of_gravity_rate()),
            quaternion_rate(self.attitude.value, omega),
        ))
