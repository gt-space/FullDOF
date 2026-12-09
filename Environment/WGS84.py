"""WGS84 Earth: ellipsoid geometry, rotation and J2 gravitation.

Frames
------
ECI   Earth-centred inertial. Origin at Earth's centre, +Z along the spin axis
      (north), +X through the prime meridian at launch (t = 0). It coincides
      with ECEF at launch and does not rotate.
ECEF  Earth-centred, Earth-fixed. Same origin and +Z as ECI; turns about +Z
      at ROTATION_RATE, so ECI = Rz(ROTATION_RATE * t) @ ECEF.
ENU   Local level at a geodetic latitude and longitude: East, North, Up.
NED   Local level: North, East, Down.

Angles are in radians unless a name says otherwise. Heights are WGS84
ellipsoidal heights [m].
"""

import numpy as np


# ---- WGS84 Constants ---- #
SEMI_MAJOR_AXIS = 6378137.0                 # a [m]
FLATTENING = 1.0 / 298.257223563            # f
ECCENTRICITY_SQUARED = FLATTENING * (2.0 - FLATTENING)
GRAVITATIONAL_PARAMETER = 3.986004418e14    # GM [m^3/s^2]
ROTATION_RATE = 7.292115e-5                 # Earth rotation rate [rad/s]
J2 = 1.08262668e-3                          # second zonal harmonic (EGM2008)

ANGULAR_VELOCITY = np.array([0.0, 0.0, ROTATION_RATE])  # ECI and ECEF [rad/s]



# ---- Earth Rotation ---- #
def rotation_ecef_to_eci(time):
    """Rotation matrix taking ECEF components to ECI at `time` seconds after launch."""
    angle = ROTATION_RATE * float(time)
    c, s = np.cos(angle), np.sin(angle)
    return np.array([
        [c, -s, 0.0],
        [s,  c, 0.0],
        [0.0, 0.0, 1.0],
    ])



# ---- Geodetic Coordinates ---- #
def geodetic_to_ecef(latitude, longitude, height):
    """ECEF position [m] of a geodetic latitude, longitude [rad] and height [m]."""
    sin_lat, cos_lat = np.sin(latitude), np.cos(latitude)
    n = SEMI_MAJOR_AXIS / np.sqrt(1.0 - ECCENTRICITY_SQUARED * sin_lat**2)
    return np.array([
        (n + height) * cos_lat * np.cos(longitude),
        (n + height) * cos_lat * np.sin(longitude),
        (n * (1.0 - ECCENTRICITY_SQUARED) + height) * sin_lat,
    ])


def ecef_to_geodetic(position):
    """Geodetic latitude, longitude [rad] and height [m] of an ECEF position.

    Fixed-point iteration on latitude; converges to well below a millimetre
    from the surface to orbital heights.
    """
    x, y, z = np.asarray(position, dtype=float)
    p = np.hypot(x, y)
    longitude = np.arctan2(y, x)
    latitude = np.arctan2(z, p * (1.0 - ECCENTRICITY_SQUARED))

    for _ in range(6):
        sin_lat = np.sin(latitude)
        n = SEMI_MAJOR_AXIS / np.sqrt(1.0 - ECCENTRICITY_SQUARED * sin_lat**2)
        latitude = np.arctan2(z + ECCENTRICITY_SQUARED * n * sin_lat, p)

    sin_lat, cos_lat = np.sin(latitude), np.cos(latitude)
    height = (
        p * cos_lat + z * sin_lat
        - SEMI_MAJOR_AXIS * np.sqrt(1.0 - ECCENTRICITY_SQUARED * sin_lat**2)
    )
    return latitude, longitude, height



# ---- Local Level Frames ---- #
def rotation_enu_to_ecef(latitude, longitude):
    """Rotation matrix taking local East-North-Up components to ECEF."""
    sin_lat, cos_lat = np.sin(latitude), np.cos(latitude)
    sin_lon, cos_lon = np.sin(longitude), np.cos(longitude)
    east = [-sin_lon, cos_lon, 0.0]
    north = [-sin_lat * cos_lon, -sin_lat * sin_lon, cos_lat]
    up = [cos_lat * cos_lon, cos_lat * sin_lon, sin_lat]
    return np.column_stack((east, north, up))


def rotation_ned_to_ecef(latitude, longitude):
    """Rotation matrix taking local North-East-Down components to ECEF."""
    east, north, up = rotation_enu_to_ecef(latitude, longitude).T
    return np.column_stack((north, east, -up))



# ---- Gravitation ---- #
def gravitation(position):
    """Gravitational acceleration [m/s^2] of a point mass plus J2.

    `position` is geocentric with +Z on the spin axis, so ECI and ECEF both
    work and the result is in the same frame. This is gravitation only: the
    centrifugal part of "normal gravity" comes from the Earth's rotation,
    which an inertial frame carries in the velocity.
    """
    r = np.asarray(position, dtype=float)
    radius = np.linalg.norm(r)
    z_ratio_sq = (r[2] / radius)**2
    j2_term = 1.5 * J2 * (SEMI_MAJOR_AXIS / radius)**2

    scale = -GRAVITATIONAL_PARAMETER / radius**3
    return scale * np.array([
        r[0] * (1.0 + j2_term * (1.0 - 5.0 * z_ratio_sq)),
        r[1] * (1.0 + j2_term * (1.0 - 5.0 * z_ratio_sq)),
        r[2] * (1.0 + j2_term * (3.0 - 5.0 * z_ratio_sq)),
    ])
