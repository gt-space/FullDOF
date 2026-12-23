import numpy as np
from scipy.interpolate import interpn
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
    TERRAIN_MAP,
    POSITION,
    POSITION_ECEF,
    POSITION_ECI,
    EARTH_RATE_LAUNCH,
    LATITUDE,
    LONGITUDE,
    ALTITUDE,
    ALTITUDE_RATE,
    VELOCITY,
    TERRAIN_HEIGHT,
    HEIGHT_ABOVE_TERRAIN,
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

    N = SEMI_MAJOR_AXIS / np.sqrt(1.0 - ECCENTRICITY_SQUARED * np.sin(latitude)**2)

    return np.array([
        (N + height) * np.cos(latitude) * np.cos(longitude),
        (N + height) * np.cos(latitude) * np.sin(longitude),
        (N * (1.0 - ECCENTRICITY_SQUARED) + height) * np.sin(latitude),
    ])




# ---- Local ENU to ECEF ---- #
def enu_to_ecef_matrix(latitude_deg, longitude_deg):
    """Rotation from launch ENU to ECEF."""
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




# ---- Launch Site ---- #
PAD_HEIGHT = float(interpn(
    (
        TERRAIN_MAP.read(f"{CONFIG.TERRAIN_GROUP}/axes/latitude"),
        TERRAIN_MAP.read(f"{CONFIG.TERRAIN_GROUP}/axes/longitude"),
    ),
    TERRAIN_MAP.read(f"{CONFIG.TERRAIN_GROUP}/outputs/height"),
    [[CONFIG.LATITUDE, CONFIG.LONGITUDE]],
)[0])

PAD_POSITION_ECEF = geodetic_to_ecef(CONFIG.LATITUDE, CONFIG.LONGITUDE, PAD_HEIGHT)
ROTATION_LAUNCH_TO_ECEF = enu_to_ecef_matrix(CONFIG.LATITUDE, CONFIG.LONGITUDE)

# Earth's rotation, about +Z in both ECEF and ECI
EARTH_RATE_ECEF = np.array([0.0, 0.0, EARTH_RATE if CONFIG.EARTH_ROTATION else 0.0])
EARTH_RATE_LAUNCH.value = ROTATION_LAUNCH_TO_ECEF.T @ EARTH_RATE_ECEF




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




class AltitudeRate(Component):

    def __init__(
        self,
        name: str,
        network: Network,
        latitude: State,
        longitude: State,
        velocity: StateArray,
        altitude_rate: State,
    ):
        self.setup()

    def evaluate_states(self):
        up = enu_to_ecef_matrix(self.latitude.value, self.longitude.value)[:, 2]
        velocity_ecef = ROTATION_LAUNCH_TO_ECEF @ self.velocity.value
        self.altitude_rate.value = float(up @ velocity_ecef)




AltitudeRate = AltitudeRate(
    "Altitude Rate",
    Vehicle,
    latitude=LATITUDE,
    longitude=LONGITUDE,
    velocity=VELOCITY,
    altitude_rate=ALTITUDE_RATE,
)




# ---- Inertial Position ---- #
# ECI shares ECEF's origin and +Z axis, and lines up with it at launch (t = 0).
def ecef_to_eci_matrix(time):
    """Rotation from ECEF to ECI, with time in seconds since launch."""
    angle = EARTH_RATE_ECEF[2] * time
    sine, cosine = np.sin(angle), np.cos(angle)

    return np.array([
        [cosine, -sine, 0.0],
        [  sine, cosine, 0.0],
        [   0.0,   0.0, 1.0],
    ])


ROTATION_ECEF_TO_ECI = State()
ROTATION_ECEF_TO_ECI <<= lambda: ecef_to_eci_matrix(Vehicle.time.value)

POSITION_ECI <<= ROTATION_ECEF_TO_ECI @ POSITION_ECEF




Terrain = Map.from_hdf5(
    "Terrain",
    Vehicle,
    CONFIG.TERRAIN_MAP,
    group=CONFIG.TERRAIN_GROUP,
    inputs={
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
    },
    extrapolate=False,
)

TERRAIN_HEIGHT <<= Terrain.height
HEIGHT_ABOVE_TERRAIN <<= ALTITUDE - TERRAIN_HEIGHT
