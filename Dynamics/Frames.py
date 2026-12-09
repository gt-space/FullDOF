import numpy as np

from Environment import WGS84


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



# ---- Rotation Matrix to Quaternion ---- #
def rotation_matrix_to_quaternion(rotation):
    """Scalar-first unit quaternion of a rotation matrix (inverse of the above)."""
    m = np.asarray(rotation, dtype=float)
    trace = np.trace(m)

    # Shepperd's method: divide by the largest of the four candidates.
    candidates = np.array([trace, m[0, 0], m[1, 1], m[2, 2]])
    i = int(np.argmax(candidates))

    if i == 0:
        s = 2.0 * np.sqrt(1.0 + trace)
        q = [0.25 * s, (m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s]
    elif i == 1:
        s = 2.0 * np.sqrt(1.0 + m[0, 0] - m[1, 1] - m[2, 2])
        q = [(m[2, 1] - m[1, 2]) / s, 0.25 * s, (m[0, 1] + m[1, 0]) / s, (m[0, 2] + m[2, 0]) / s]
    elif i == 2:
        s = 2.0 * np.sqrt(1.0 + m[1, 1] - m[0, 0] - m[2, 2])
        q = [(m[0, 2] - m[2, 0]) / s, (m[0, 1] + m[1, 0]) / s, 0.25 * s, (m[1, 2] + m[2, 1]) / s]
    else:
        s = 2.0 * np.sqrt(1.0 + m[2, 2] - m[0, 0] - m[1, 1])
        q = [(m[1, 0] - m[0, 1]) / s, (m[0, 2] + m[2, 0]) / s, (m[1, 2] + m[2, 1]) / s, 0.25 * s]

    q = np.asarray(q)
    q /= np.linalg.norm(q)
    return q if q[0] >= 0.0 else -q



# ---- Euler Angles to Rotation Matrix ---- #
def rotation_body_to_ned(yaw, pitch, roll):
    """Body-to-NED rotation matrix of 3-2-1 (yaw, pitch, roll) Euler angles [rad]."""
    cy, sy = np.cos(yaw), np.sin(yaw)
    cp, sp = np.cos(pitch), np.sin(pitch)
    cr, sr = np.cos(roll), np.sin(roll)

    return np.array([
        [cp * cy, sr * sp * cy - cr * sy, cr * sp * cy + sr * sy],
        [cp * sy, sr * sp * sy + cr * cy, cr * sp * sy - sr * cy],
        [-sp,     sr * cp,                cr * cp],
    ])



# ---- Initial Launch Orientation ---- #
def quaternion_from_rail(inclination_deg, heading_deg, latitude_deg, longitude_deg):
    """Body-to-ECI quaternion of a vehicle sitting on the rail at launch (t = 0).

    Body +X (the nose) points along the rail: `inclination_deg` above the
    horizon, toward compass heading `heading_deg` (clockwise from true north).
    Body +Y stays horizontal, so the body is at yaw = heading,
    pitch = inclination, roll = 0 from local North-East-Down. ECI and ECEF
    coincide at launch.
    """
    latitude, longitude = np.deg2rad(latitude_deg), np.deg2rad(longitude_deg)

    body_to_ned = rotation_body_to_ned(
        np.deg2rad(heading_deg),
        np.deg2rad(inclination_deg),
        0.0,
    )
    body_to_eci = (
        WGS84.rotation_ecef_to_eci(0.0)
        @ WGS84.rotation_ned_to_ecef(latitude, longitude)
        @ body_to_ned
    )

    return rotation_matrix_to_quaternion(body_to_eci)
