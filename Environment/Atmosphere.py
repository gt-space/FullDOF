from fullflow import (
    Map,
)

import CONFIGURATION as CONFIG
from Vehicle import (
    Vehicle,
    ALTITUDE,
    AMBIENT_PRESSURE,
    AMBIENT_TEMPERATURE,
    AMBIENT_DENSITY,
)


Atmosphere = Map.from_hdf5(
    "Atmosphere",
    Vehicle,
    CONFIG.ATMOSPHERE_MAP,
    group=CONFIG.ATMOSPHERE_GROUP,
    inputs={
        "altitude": ALTITUDE,
    },
    extrapolate=True
)

AMBIENT_PRESSURE <<= Atmosphere.pressure
AMBIENT_TEMPERATURE <<= Atmosphere.temperature
AMBIENT_DENSITY <<= Atmosphere.density

# The map's gravity output is WGS84 normal gravity, which already includes the
# centrifugal term. The ECI equations of motion need gravitation alone, so
# gravity comes from Environment/Earth.py instead.
