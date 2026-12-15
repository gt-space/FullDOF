from fullflow import Map

import CONFIGURATION as CONFIG
from MapData import read_metadata
from Vehicle import (
    Vehicle,
    GEODETIC_ALTITUDE,
    AMBIENT_PRESSURE,
    AMBIENT_TEMPERATURE,
    AMBIENT_DENSITY,
)


metadata = read_metadata(CONFIG.ATMOSPHERE_MAP, CONFIG.ATMOSPHERE_GROUP)
if metadata.get("altitude_reference") != "WGS84 ellipsoid":
    raise ValueError("Atmosphere map uses an outdated altitude reference; run AtmosphereMapGenerator.py.")

Atmosphere = Map.from_hdf5(
    "Atmosphere",
    Vehicle,
    CONFIG.ATMOSPHERE_MAP,
    group=CONFIG.ATMOSPHERE_GROUP,
    inputs={"altitude": GEODETIC_ALTITUDE},
    extrapolate=False,
)

AMBIENT_PRESSURE <<= Atmosphere.pressure
AMBIENT_TEMPERATURE <<= Atmosphere.temperature
AMBIENT_DENSITY <<= Atmosphere.density
