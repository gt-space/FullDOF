import numpy as np


# ---- Attitude ---- #
def quaternion_to_matrix(quaternion):
    """Matrix from body axes to launch axes."""

    w, x, y, z = quaternion / np.sqrt(quaternion @ quaternion)

    return np.array([
        [1 - 2*(y*y + z*z), 2*(x*y - w*z), 2*(x*z + w*y)],
        [2*(x*y + w*z), 1 - 2*(x*x + z*z), 2*(y*z - w*x)],
        [2*(x*z - w*y), 2*(y*z + w*x), 1 - 2*(x*x + y*y)],
    ])


def quaternion_rate(quaternion, angular_velocity):
    """How fast the quaternion changes, for an angular velocity in body axes."""

    w, x, y, z = quaternion
    p, q, r = angular_velocity

    rate = 0.5 * np.array([
        -x*p - y*q - z*r,
        w*p + y*r - z*q,
        w*q + z*p - x*r,
        w*r + x*q - y*p,
    ])

    # The second part keeps its length at one
    return rate + (1.0 - quaternion @ quaternion) * quaternion


# ---- Turning a Part ---- #
def cross_matrix(vector):
    """cross_matrix(a) @ b is the cross product of a and b."""

    x, y, z = vector

    return np.array([
        [0.0, -z, y],
        [z, 0.0, -x],
        [-y, x, 0.0],
    ])


def rotation_to_matrix(rotation):
    """Matrix that turns a vector by the angles about x, y and z [rad]."""

    angle = np.sqrt(rotation @ rotation)
    K = cross_matrix(rotation)

    if angle < 1e-6:
        return np.eye(3) + K

    return np.eye(3) + np.sin(angle) / angle * K + (1.0 - np.cos(angle)) / angle**2 * K @ K


def rotation_to_angular_velocity(rotation, rotation_rate):
    """Angular velocity of something whose rotation is changing [rad/s]."""

    angle = np.sqrt(rotation @ rotation)
    K = cross_matrix(rotation)

    if angle < 1e-3:
        return rotation_rate + 0.5 * K @ rotation_rate

    return (
        np.eye(3)
        + (1.0 - np.cos(angle)) / angle**2 * K
        + (angle - np.sin(angle)) / angle**3 * K @ K
    ) @ rotation_rate
