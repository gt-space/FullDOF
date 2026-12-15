import json

import h5py
import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
    Map,
)

import CONFIGURATION as CONFIG
from Vehicle import (
    Vehicle,
    POSITION,
    POSITION_ECEF,
    LATITUDE,
    LONGITUDE,
    ALTITUDE,
    GROUND_HEIGHT,
    HEIGHT_ABOVE_GROUND,
)


# ---- WGS84 Constants ---- #
SEMI_MAJOR_AXIS = 6378137.0                             # a [m]
FLATTENING = 1.0 / 298.257223563                        # f
ECCENTRICITY_SQUARED = FLATTENING * (2.0 - FLATTENING)  # e^2


GRAVITATIONAL_PARAMETER = 3.986004418e14
J2 = 1.082629821313e-3
EARTH_RATE = 7.292115e-5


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

def ecef_to_geodetic(position):
    x, y, z = np.asarray(position, dtype=float)
    p = np.hypot(x, y)
    if not np.isfinite([x, y, z]).all() or np.hypot(p, z) == 0:
        raise ValueError("Invalid ECEF position")

    longitude = np.arctan2(y, x)
    latitude = np.arctan2(z, p * (1.0 - ECCENTRICITY_SQUARED))

    for _ in range(12):
        N = SEMI_MAJOR_AXIS / np.sqrt(1.0 - ECCENTRICITY_SQUARED * np.sin(latitude)**2)
        updated = np.arctan2(z + ECCENTRICITY_SQUARED * N * np.sin(latitude), p)
        if abs(updated - latitude) < 1e-13:
            latitude = updated
            break
        latitude = updated
    else:
        raise ValueError("Geodetic latitude did not converge")

    height = (
        p * np.cos(latitude) + z * np.sin(latitude)
        - SEMI_MAJOR_AXIS * np.sqrt(1.0 - ECCENTRICITY_SQUARED * np.sin(latitude)**2)
    )

    return np.rad2deg(latitude), np.rad2deg(longitude), height


def gravitation(position):
    x, y, z = np.asarray(position, dtype=float)
    radius = np.linalg.norm(position)
    if not np.isfinite(radius) or radius == 0.0:
        raise ValueError("Invalid position for gravity")

    q = 1.5 * J2 * (SEMI_MAJOR_AXIS / radius)**2
    t = 5.0 * (z / radius)**2
    return -GRAVITATIONAL_PARAMETER / radius**3 * np.array([
        x * (1.0 + q * (1.0 - t)),
        y * (1.0 + q * (1.0 - t)),
        z * (1.0 + q * (3.0 - t)),
    ])


def centrifugal(position):
    x, y, _ = np.asarray(position, dtype=float)
    return EARTH_RATE**2 * np.array([x, y, 0.0])


# ---- Launch Site ---- #
with h5py.File(CONFIG.TERRAIN_MAP, "r") as file:
    metadata = json.loads(file[CONFIG.TERRAIN_GROUP].attrs["metadata"])

if not np.allclose(
    [metadata["pad_latitude_deg"], metadata["pad_longitude_deg"]],
    [CONFIG.LATITUDE, CONFIG.LONGITUDE],
    rtol=0.0,
    atol=1e-8,
):
    raise ValueError("Terrain map launch location differs from configuration; regenerate it.")

PAD_HEIGHT = float(metadata["pad_height_m"])

PAD_POSITION_ECEF = geodetic_to_ecef(CONFIG.LATITUDE, CONFIG.LONGITUDE, PAD_HEIGHT)
ROTATION_LAUNCH_TO_ECEF = enu_to_ecef_matrix(CONFIG.LATITUDE, CONFIG.LONGITUDE)
EARTH_RATE_LAUNCH = ROTATION_LAUNCH_TO_ECEF.T @ np.array([0.0, 0.0, EARTH_RATE])


def launch_to_ecef(position):
    return PAD_POSITION_ECEF + ROTATION_LAUNCH_TO_ECEF @ position


class Earth(Component):

    def __init__(
        self,
        name: str,
        network: Network,
        position: StateArray,
        position_ecef: StateArray,
        latitude: State,
        longitude: State,
        altitude: State,
    ):
        self.setup()

    def evaluate_states(self):
        position = launch_to_ecef(self.position.value)
        latitude, longitude, altitude = ecef_to_geodetic(position)

        self.position_ecef.value = position
        self.latitude.value = latitude
        self.longitude.value = longitude
        self.altitude.value = altitude


POSITION_ECEF.value = launch_to_ecef(np.asarray(CONFIG.POSITION, dtype=float))
LATITUDE.value, LONGITUDE.value, ALTITUDE.value = ecef_to_geodetic(POSITION_ECEF.value)

Earth = Earth(
    "Earth",
    Vehicle,
    position=POSITION,
    position_ecef=POSITION_ECEF,
    latitude=LATITUDE,
    longitude=LONGITUDE,
    altitude=ALTITUDE,
)

Terrain = Map.from_hdf5(
    "Terrain",
    Vehicle,
    CONFIG.TERRAIN_MAP,
    group=CONFIG.TERRAIN_GROUP,
    inputs={"latitude": LATITUDE, "longitude": LONGITUDE},
    extrapolate=False,
)

GROUND_HEIGHT <<= Terrain.height
HEIGHT_ABOVE_GROUND <<= ALTITUDE - GROUND_HEIGHT
