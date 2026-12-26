import numpy as np


# ---- Cross Product ---- #
def cross(a, b):
    """Cross product of two 3-vectors. np.cross is several times slower for a single pair."""

    ax, ay, az = a
    bx, by, bz = b

    return np.array([ay*bz - az*by, az*bx - ax*bz, ax*by - ay*bx])


# ---- Quaternion to Rotation Matrix ---- #
def quaternion_to_rotation_matrix(quaternion):
    """Matrix from body axes to launch axes."""

    q0, q1, q2, q3 = quaternion / np.linalg.norm(quaternion)

    return np.array([
        [
            1 - 2*(q2**2 + q3**2),
            2*(q1*q2 - q0*q3),
            2*(q1*q3 + q0*q2),
        ],
        [
            2*(q1*q2 + q0*q3),
            1 - 2*(q1**2 + q3**2),
            2*(q2*q3 - q0*q1),
        ],
        [
            2*(q1*q3 - q0*q2),
            2*(q2*q3 + q0*q1),
            1 - 2*(q1**2 + q2**2),
        ],
    ])
