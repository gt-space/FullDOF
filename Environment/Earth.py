import numpy as np
from fullflow import Component, Network, State, StateArray, Map

import CONFIGURATION as CONFIG
from MapData import read_pad_height
from Vehicle import (
    Vehicle, POSITION, POSITION_ECEF, LATITUDE, LONGITUDE,
    GEODETIC_ALTITUDE, ALTITUDE, GROUND_HEIGHT, HEIGHT_ABOVE_GROUND,
)
from .WGS84 import (
    EARTH_RATE, geodetic_to_ecef, ecef_to_geodetic, enu_to_ecef_matrix,
)


PAD_HEIGHT = read_pad_height(
    CONFIG.TERRAIN_MAP, CONFIG.TERRAIN_GROUP, CONFIG.LATITUDE, CONFIG.LONGITUDE,
)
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
        geodetic_altitude: State,
    ):
        self.setup()

    def evaluate_states(self):
        position = launch_to_ecef(self.position.value)
        latitude, longitude, altitude = ecef_to_geodetic(position)

        self.position_ecef.value = position
        self.latitude.value = latitude
        self.longitude.value = longitude
        self.geodetic_altitude.value = altitude


POSITION_ECEF.value = launch_to_ecef(np.asarray(CONFIG.POSITION, dtype=float))
LATITUDE.value, LONGITUDE.value, GEODETIC_ALTITUDE.value = ecef_to_geodetic(POSITION_ECEF.value)

Earth = Earth(
    "Earth",
    Vehicle,
    position=POSITION,
    position_ecef=POSITION_ECEF,
    latitude=LATITUDE,
    longitude=LONGITUDE,
    geodetic_altitude=GEODETIC_ALTITUDE,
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
ALTITUDE <<= GEODETIC_ALTITUDE - PAD_HEIGHT
HEIGHT_ABOVE_GROUND <<= GEODETIC_ALTITUDE - GROUND_HEIGHT
