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
    GRAVITY,
    WIND_X,
    WIND_Y,
    WIND_Z,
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
GRAVITY <<= Atmosphere.gravity



# ---- Winds: East, North, Up = Inertial X, Y, Z ---- #
if CONFIG.ATMOSPHERE_WINDS:
    if not hasattr(Atmosphere, "wind_east"):
        raise RuntimeError(
            f"{CONFIG.ATMOSPHERE_MAP} has no winds. Regenerate it with "
            "AtmosphereMapGenerator.py, or set ATMOSPHERE_WINDS = False."
        )
    WIND_X <<= Atmosphere.wind_east
    WIND_Y <<= Atmosphere.wind_north
    WIND_Z <<= Atmosphere.wind_up
