import numpy as np


# ---- Cross Product ---- #
def cross(a, b):
    """Cross product of two 3-vectors. np.cross is several times slower for a single pair."""
    ax, ay, az = a
    bx, by, bz = b
    return np.array([ay*bz - az*by, az*bx - ax*bz, ax*by - ay*bx])


# ---- Quaternion to Rotation Matrix ---- #
def quaternion_to_rotation_matrix(quaternion):
    """
    Convert a quaternion to a rotation matrix.
    Matrix from body frame to inertial frame.
    """
    q = np.asarray(quaternion, dtype=float)

    norm = np.linalg.norm(q)

    if not np.isfinite(norm) or norm <= 1e-12:
        raise ValueError("Invalid orientation quaternion.")

    q0, q1, q2, q3 = q / norm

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






# ---- Initial Launch Orientation ---- #
def quaternion_from_rail(inclination_deg, heading_deg, body_axis):
    """Orientation quaternion that points the body axis (toward the nose) up the rail."""
    roll = np.deg2rad(inclination_deg - 90.0) / 2.0
    yaw = -np.deg2rad(heading_deg) / 2.0

    # Rotation from +Z to the rail
    rail = np.array([
        np.cos(yaw) * np.cos(roll),
        np.cos(yaw) * np.sin(roll),
        np.sin(yaw) * np.sin(roll),
        np.sin(yaw) * np.cos(roll),
    ])

    # Shortest rotation from the body axis to +Z
    x, y, z = np.asarray(body_axis, dtype=float) / np.linalg.norm(body_axis)
    align = np.array([1.0 + z, y, -x, 0.0])

    if np.linalg.norm(align) < 1e-9:    # the axis is -Z, so turn it over about X
        align = np.array([0.0, 1.0, 0.0, 0.0])

    return quaternion_product(rail, align / np.linalg.norm(align))


def quaternion_product(a, b):
    """Quaternion that rotates by b, then by a."""
    return np.r_[
        a[0] * b[0] - a[1:] @ b[1:],
        a[0] * b[1:] + b[0] * a[1:] + np.cross(a[1:], b[1:]),
    ]
