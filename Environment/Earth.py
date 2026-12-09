import numpy as np

import CONFIGURATION as CONFIG
from Vehicle import (
    Vehicle,
    POSITION,
    VELOCITY,
    ROTATION_ECEF_TO_INERTIAL,
    POSITION_ECEF,
    GEODETIC_LATITUDE,
    GEODETIC_LONGITUDE,
    GEODETIC_HEIGHT,
    ALTITUDE,
    ROTATION_ENU_TO_INERTIAL,
    POSITION_PAD_ENU,
    VELOCITY_GROUND_INERTIAL,
    VELOCITY_GROUND_ENU,
    GRAVITY_INERTIAL,
    GRAVITY,
)
from .EarthFixed import EarthFixed


# ---- Earth-Fixed Position, Local Level and Gravitation ---- #
Earth = EarthFixed(
    "Earth",
    Vehicle,
    position_inertial=POSITION,
    velocity_inertial=VELOCITY,
    time=Vehicle.time,
    pad_latitude=np.deg2rad(CONFIG.LATITUDE),
    pad_longitude=np.deg2rad(CONFIG.LONGITUDE),
    pad_height=CONFIG.ELEVATION,
    rotation_ecef_to_inertial=ROTATION_ECEF_TO_INERTIAL,
    position_ecef=POSITION_ECEF,
    latitude=GEODETIC_LATITUDE,
    longitude=GEODETIC_LONGITUDE,
    height=GEODETIC_HEIGHT,
    rotation_enu_to_inertial=ROTATION_ENU_TO_INERTIAL,
    position_pad_enu=POSITION_PAD_ENU,
    velocity_ground_inertial=VELOCITY_GROUND_INERTIAL,
    velocity_ground_enu=VELOCITY_GROUND_ENU,
    gravity_inertial=GRAVITY_INERTIAL,
)


# ---- Altitude Above the Pad (the atmosphere map's axis) ---- #
ALTITUDE <<= GEODETIC_HEIGHT - CONFIG.ELEVATION


# ---- Gravity Magnitude ---- #
GRAVITY <<= GRAVITY_INERTIAL.norm()
