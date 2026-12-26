import numpy as np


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
