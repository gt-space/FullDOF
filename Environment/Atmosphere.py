"""Atmosphere and winds. ATMOSPHERE_REALIZATION and WIND_REALIZATION pick which (0 = mean)."""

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
    LATITUDE,
    LONGITUDE,
    ATMOSPHERE_REALIZATION,
    WIND_REALIZATION,
    AMBIENT_PRESSURE,
    AMBIENT_TEMPERATURE,
    AMBIENT_DENSITY,
    AMBIENT_SPEED_OF_SOUND,
    AMBIENT_DYNAMIC_VISCOSITY,
    WIND_X,
    WIND_Y,
    WIND_Z,
)


AXES = {"altitude": ALTITUDE, "latitude": LATITUDE, "longitude": LONGITUDE}


def read_realizations(filename, group, output_names):
    """Stack the mean and the dispersed groups along a last, realization axis."""
    if not filename.is_file():
        raise RuntimeError(f"{filename} does not exist. Run Generators.AtmosphereMapGenerator.")

    with h5py.File(filename, "r") as file:
        if group not in file or sorted(file[f"{group}/axes"]) != sorted(AXES):
            raise RuntimeError(f"{filename} has no altitude, latitude and longitude {group} map. Run Generators.AtmosphereMapGenerator.")

        realizations = json.loads(file[group].attrs["metadata"]).get("realizations", 0)
        groups = [group] + [f"{group}_{number:04d}" for number in range(1, realizations + 1)]

        axes = {name: file[f"{group}/axes/{name}"][()] for name in AXES}
        shape = tuple(len(values) for values in axes.values())
        outputs = {name: np.empty((*shape, len(groups))) for name in output_names}
        for index, name in enumerate(groups):
            if name not in file or any(not np.array_equal(file[f"{name}/axes/{axis}"][()], axes[axis]) for axis in AXES):
                raise RuntimeError(f"{filename}: {name!r} is missing or on a different grid. Run Generators.AtmosphereMapGenerator.")
            for output in output_names:
                outputs[output][..., index] = file[f"{name}/outputs/{output}"][()]

    return axes, outputs, realizations


def realization_map(name, filename, group, output_names, realization):
    axes, outputs, realizations = read_realizations(Path(__file__).resolve().parents[1] / filename, group, output_names)
    inputs = dict(AXES)

    if realizations:
        inputs["realization"] = realization
        axes["realization"] = np.arange(realizations + 1.0)
    else:
        if realization.value != 0.0:
            raise ValueError(f"{filename} holds only the mean; set {group.upper()}_REALIZATION = 0.")
        outputs = {output: values[..., 0] for output, values in outputs.items()}

    component = Map(name, Vehicle, inputs=inputs, axes=axes, outputs=outputs, extrapolate=False)

    # Free the Map's input tables, which fullflow would otherwise copy at every snapshot
    component.outputs.value = {}
    component.outputs.clear_previous()
    return component


# ---- Atmosphere ---- #
Atmosphere = realization_map(
    "Atmosphere",
    CONFIG.ATMOSPHERE_MAP,
    CONFIG.ATMOSPHERE_GROUP,
    ["pressure", "temperature", "density", "speed_of_sound", "dynamic_viscosity"],
    ATMOSPHERE_REALIZATION,
)

AMBIENT_PRESSURE <<= Atmosphere.pressure
AMBIENT_TEMPERATURE <<= Atmosphere.temperature
AMBIENT_DENSITY <<= Atmosphere.density
AMBIENT_SPEED_OF_SOUND <<= Atmosphere.speed_of_sound
AMBIENT_DYNAMIC_VISCOSITY <<= Atmosphere.dynamic_viscosity


# ---- Wind ---- #
Wind = realization_map(
    "Wind",
    CONFIG.WIND_MAP,
    CONFIG.WIND_GROUP,
    ["wind_east", "wind_north", "wind_up"],
    WIND_REALIZATION,
)

WIND_X <<= Wind.wind_east
WIND_Y <<= Wind.wind_north
WIND_Z <<= Wind.wind_up
