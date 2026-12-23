from fullflow import (
    Map,
)

import CONFIGURATION as CONFIG
from Vehicle import (
    Vehicle,
    ALTITUDE,
    LATITUDE,
    LONGITUDE,
    AMBIENT_PRESSURE,
    AMBIENT_TEMPERATURE,
    AMBIENT_DENSITY,
    AMBIENT_SPEED_OF_SOUND,
)


Atmosphere = Map.from_hdf5(
    "Atmosphere",
    Vehicle,
    CONFIG.ATMOSPHERE_MAP,
    group=CONFIG.ATMOSPHERE_GROUP,
    inputs={
        "altitude": ALTITUDE,
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
    },
    extrapolate=False,
)

AMBIENT_PRESSURE <<= Atmosphere.pressure
AMBIENT_TEMPERATURE <<= Atmosphere.temperature
AMBIENT_DENSITY <<= Atmosphere.density

AMBIENT_SPEED_OF_SOUND <<= Atmosphere.speed_of_sound
