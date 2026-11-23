import numpy as np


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
def quaternion_from_rail(inclination_deg, heading_deg):
    """Orientation quaternion from rail geometry"""
    roll = np.deg2rad(inclination_deg - 90.0) / 2.0
    yaw = -np.deg2rad(heading_deg) / 2.0

    return np.array([
        np.cos(yaw) * np.cos(roll),
        np.cos(yaw) * np.sin(roll),
        np.sin(yaw) * np.sin(roll),
        np.sin(yaw) * np.cos(roll),
    ])
