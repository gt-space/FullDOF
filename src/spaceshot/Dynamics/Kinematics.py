"""Where a Body is and which way it points."""

import numpy as np

from .Frames import quaternion_rate, quaternion_to_matrix
from .Kinetics import center_of_gravity_rate


def evaluate_kinematics(body):

    R = quaternion_to_matrix(body.attitude.value)

    body.body_to_launch.value = R
    body.velocity_body.value = R.T @ body.velocity.value
    body.center_of_gravity_position.value = body.position.value + R @ body.inertia.center_of_gravity.value


def placement(body, position, attitude):
    """Position of the center of gravity in the launch frame, and the attitude."""

    R = quaternion_to_matrix(attitude)

    return np.concatenate((position + R @ body.inertia.center_of_gravity.value, attitude))


def placement_rate(body):
    """How fast the placement changes."""

    R = body.body_to_launch.value
    v = body.velocity_body.value
    omega = body.angular_velocity.value
    c = body.inertia.center_of_gravity.value

    return np.concatenate((
        R @ (v + np.cross(omega, c) + center_of_gravity_rate(body)),
        quaternion_rate(body.attitude.value, omega),
    ))
