"""Atmosphere and winds over the pad. ATMOSPHERE_REALIZATION picks the column (0 = mean)."""

import json
from pathlib import Path

import h5py
import numpy as np
from fullflow import (
    Map,
)

import CONFIGURATION as CONFIG
from Vehicle import (
    Vehicle,
    ALTITUDE,
    ATMOSPHERE_REALIZATION,
    AMBIENT_PRESSURE,
    AMBIENT_TEMPERATURE,
    AMBIENT_DENSITY,
    AMBIENT_SPEED_OF_SOUND,
    WIND_X,
    WIND_Y,
    WIND_Z,
)


OUTPUTS = ["pressure", "temperature", "density", "speed_of_sound"]
if CONFIG.ATMOSPHERE_WINDS:
    OUTPUTS += ["wind_east", "wind_north", "wind_up"]


def read_atmospheres(filename, group, outputs):
    with h5py.File(filename, "r") as file:
        if group not in file:
            raise RuntimeError(f"{filename} has no atmosphere group {group!r}. Regenerate it with AtmosphereMapGenerator.py.")

        metadata = json.loads(file[group].attrs.get("metadata", "{}"))
        if "realizations" not in metadata:
            raise RuntimeError(
                f"{filename} is not an openatm atmosphere column map. "
                "Regenerate it with AtmosphereMapGenerator.py."
            )
        groups = [group] + [f"{group}_{number:04d}" for number in range(1, int(metadata["realizations"]) + 1)]

        altitude = file[f"{group}/axes/altitude"][()]
        stacked = {output: np.empty((len(altitude), len(groups))) for output in outputs}
        for column, name in enumerate(groups):
            if name not in file:
                raise RuntimeError(f"{filename} is missing atmosphere {name!r}. Regenerate it.")
            if not np.array_equal(file[f"{name}/axes/altitude"][()], altitude):
                raise RuntimeError(f"{filename}: {name!r} has a different altitude axis from {group!r}.")
            for output in outputs:
                if output not in file[f"{name}/outputs"]:
                    raise RuntimeError(f"{filename}: {name!r} has no {output}. Regenerate it, or set ATMOSPHERE_WINDS = False.")
                stacked[output][:, column] = file[f"{name}/outputs/{output}"][()]

    return altitude, stacked


altitude, stacked = read_atmospheres(
    Path(__file__).resolve().parents[1] / CONFIG.ATMOSPHERE_MAP,
    CONFIG.ATMOSPHERE_GROUP,
    OUTPUTS,
)
REALIZATIONS = stacked[OUTPUTS[0]].shape[1] - 1

if REALIZATIONS:
    Atmosphere = Map(
        "Atmosphere",
        Vehicle,
        inputs={"altitude": ALTITUDE, "realization": ATMOSPHERE_REALIZATION},
        axes={"altitude": altitude, "realization": np.arange(REALIZATIONS + 1.0)},
        outputs=stacked,
        extrapolate=False,
    )
else:
    if ATMOSPHERE_REALIZATION.value != 0.0:
        raise ValueError(f"{CONFIG.ATMOSPHERE_MAP} holds only the mean atmosphere; set ATMOSPHERE_REALIZATION = 0.")
    Atmosphere = Map(
        "Atmosphere",
        Vehicle,
        inputs={"altitude": ALTITUDE},
        axes={"altitude": altitude},
        outputs={output: values[:, 0] for output, values in stacked.items()},
        extrapolate=False,
    )

# Free the Map's input tables, which fullflow would otherwise copy at every snapshot
Atmosphere.outputs.value = {}
Atmosphere.outputs.clear_previous()

AMBIENT_PRESSURE <<= Atmosphere.pressure
AMBIENT_TEMPERATURE <<= Atmosphere.temperature
AMBIENT_DENSITY <<= Atmosphere.density
AMBIENT_SPEED_OF_SOUND <<= Atmosphere.speed_of_sound


# ---- Winds ---- #
if CONFIG.ATMOSPHERE_WINDS:
    WIND_X <<= Atmosphere.wind_east
    WIND_Y <<= Atmosphere.wind_north
    WIND_Z <<= Atmosphere.wind_up
