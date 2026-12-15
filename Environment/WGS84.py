import numpy as np


# ---- WGS84 Constants ---- #
SEMI_MAJOR_AXIS = 6378137.0                             # a [m]
FLATTENING = 1.0 / 298.257223563                        # f
ECCENTRICITY_SQUARED = FLATTENING * (2.0 - FLATTENING)  # e^2


# ---- Geodetic to ECEF ---- #
def geodetic_to_ecef(latitude_deg, longitude_deg, height):
    """ECEF position [m] from geodetic latitude/longitude [deg] and WGS84 ellipsoidal height [m]."""
    latitude = np.deg2rad(latitude_deg)
    longitude = np.deg2rad(longitude_deg)

    # Prime-vertical radius of curvature
    N = SEMI_MAJOR_AXIS / np.sqrt(1.0 - ECCENTRICITY_SQUARED * np.sin(latitude)**2)

    return np.array([
        (N + height) * np.cos(latitude) * np.cos(longitude),
        (N + height) * np.cos(latitude) * np.sin(longitude),
        (N * (1.0 - ECCENTRICITY_SQUARED) + height) * np.sin(latitude),
    ])


# ---- Local ENU to ECEF ---- #
def enu_to_ecef_matrix(latitude_deg, longitude_deg):
    """Rotation matrix from local East-North-Up axes to ECEF axes.
    Columns are the East, North, and Up unit vectors written in ECEF."""
    latitude = np.deg2rad(latitude_deg)
    longitude = np.deg2rad(longitude_deg)

    sin_lat, cos_lat = np.sin(latitude), np.cos(latitude)
    sin_lon, cos_lon = np.sin(longitude), np.cos(longitude)

    return np.array([
        [-sin_lon, -sin_lat * cos_lon, cos_lat * cos_lon],
        [ cos_lon, -sin_lat * sin_lon, cos_lat * sin_lon],
        [     0.0,            cos_lat,           sin_lat],
    ])