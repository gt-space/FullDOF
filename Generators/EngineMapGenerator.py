"""
Engine performance map: chamber gas properties and ideal nozzle performance.

Run: python -m Generators.EngineMapGenerator
"""
import itertools
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import fullplot as fplt
import numpy as np
from scipy.constants import (
    psi,
)
from scipy.interpolate import CubicSpline
from thermoprop import Propellant, Reactants, Rocket, ThermoPropStateError

from .MapData import write_map

import CONFIGURATION as CONFIG


# ---- Output File and Group Name ---- #
FILENAME = Path(__file__).resolve().parents[1] / CONFIG.ENGINE_MAP
GROUP = CONFIG.ENGINE_GROUP

# ---- Propellants ---- #
FUEL = CONFIG.FUEL
OXIDIZER = CONFIG.OXIDIZER

FUEL_TEMPERATURE = 298.15
LOX_TEMPERATURE = 100.0

# ---- Map Settings ---- #
CHAMBER_PRESSURE_MIN = 14.0 * psi
CHAMBER_PRESSURE_MAX = 500.0 * psi
CHAMBER_PRESSURE_POINTS = 11

# RP-1/LOX forms solid carbon below a mixture ratio of about 1.15, where frozen flow cannot be solved.
# Between there and 1.5, the equilibrium throat solve often fails (see MIXTURE_RATIO_OFFSETS).
MIXTURE_RATIO_MIN = 1.5
MIXTURE_RATIO_MAX = 4.0
MIXTURE_RATIO_POINTS = 21

EXPANSION_RATIO_MIN = 2.0
EXPANSION_RATIO_MAX = 10.0
EXPANSION_RATIO_POINTS = 33

# nfz: 0 equilibrium, 1 frozen from the chamber, 2 frozen from the throat
FROZEN_AT = (None, "chamber", "throat")

# Exit-to-chamber pressure ratios solved for each point, then splined onto the expansion ratios.
# A station at a given pressure takes one evaluation; one at a given area ratio takes about 13.
EXIT_PRESSURE_RATIOS = np.geomspace(0.18, 0.006, 12)

# thermoprop 2.1.2's equilibrium throat solve fails at isolated points from round-off. Those points
# use the mean of two solves at mixture ratios offset by the first of these that works.
MIXTURE_RATIO_OFFSETS = (0.003, 0.01)

WORKERS = os.cpu_count()


AXES = [
    fplt.Axis.linear("chamber_pressure", start=CHAMBER_PRESSURE_MIN, stop=CHAMBER_PRESSURE_MAX, count=CHAMBER_PRESSURE_POINTS, units="Pa"),
    fplt.Axis.linear("mixture_ratio", start=MIXTURE_RATIO_MIN, stop=MIXTURE_RATIO_MAX, count=MIXTURE_RATIO_POINTS),
    fplt.Axis.linear("expansion_ratio", start=EXPANSION_RATIO_MIN, stop=EXPANSION_RATIO_MAX, count=EXPANSION_RATIO_POINTS),
    fplt.Axis.linear("nfz", start=0, stop=len(FROZEN_AT) - 1, count=len(FROZEN_AT)),
]

OUTPUTS = [
    # Chamber
    "temperature", "gamma", "gamma_s", "gas_constant", "density", "enthalpy", "internal_energy",
    # Nozzle (ideal; thrust coefficient and specific impulse are for matched exit pressure)
    "thrust_coefficient", "characteristic_velocity", "exit_pressure", "specific_impulse",
]


# ---- Property Evaluation ---- #
def EngineProperties(point):
    """Engine properties at one grid point, averaging two neighbors if its solve fails."""
    chamber_pressure, mixture_ratio, nfz = point

    try:
        return SolveRocket(chamber_pressure, mixture_ratio, nfz)
    except ThermoPropStateError as error:
        failure = error

    for offset in MIXTURE_RATIO_OFFSETS:
        try:
            below = SolveRocket(chamber_pressure, mixture_ratio - offset, nfz)
            above = SolveRocket(chamber_pressure, mixture_ratio + offset, nfz)
        except ThermoPropStateError:
            continue

        print(f"  Averaged mixture ratios {mixture_ratio:g} +/- {offset:g} at {chamber_pressure / psi:.1f} psia, nfz {nfz}", flush=True)
        return {name: 0.5 * (below[name] + above[name]) for name in OUTPUTS}

    raise failure


def SolveRocket(chamber_pressure, mixture_ratio, nfz):
    """Solve one chamber condition and chemistry model at every expansion ratio."""
    rocket = Rocket(
        Reactants(
            fuels=Propellant(FUEL, temperature=FUEL_TEMPERATURE),
            oxidizers=Propellant(OXIDIZER, temperature=LOX_TEMPERATURE),
            mixture_ratio=mixture_ratio,
        ),
        chamber_pressure,
        exit_pressures=chamber_pressure * EXIT_PRESSURE_RATIOS,
        frozen_at=FROZEN_AT[nfz],
    )
    chamber, exits = rocket.chamber, rocket.pressure_stations

    # Expansion ratios outside the solved pressures become NaN, which write_map rejects.
    log_area_ratio = np.log([station.area_ratio for station in exits])

    def at_expansion_ratios(values):
        return CubicSpline(log_area_ratio, values, extrapolate=False)(np.log(AXES[2].values))

    return {
        "temperature": chamber.temperature,
        "gamma": chamber.gamma,
        "gamma_s": chamber.gamma_s,
        "gas_constant": chamber.gas_constant,
        "density": chamber.density,
        "enthalpy": chamber.enthalpy,
        "internal_energy": chamber.internal_energy,
        "thrust_coefficient": at_expansion_ratios([station.thrust_coefficient for station in exits]),
        "characteristic_velocity": rocket.characteristic_velocity,
        "exit_pressure": np.exp(at_expansion_ratios(np.log([station.pressure for station in exits]))),
        "specific_impulse": at_expansion_ratios([station.specific_impulse for station in exits]),
    }


# ---- Generate Map ---- #
def generate():
    print(f"Generating {FILENAME}/{GROUP}...", flush=True)

    chamber_pressures, mixture_ratios, _, _ = (axis.values for axis in AXES)
    indices = list(itertools.product(
        range(len(chamber_pressures)), range(len(mixture_ratios)), range(len(FROZEN_AT))
    ))
    points = [(float(chamber_pressures[i]), float(mixture_ratios[j]), nfz) for i, j, nfz in indices]

    data = {name: np.empty(tuple(len(axis.values) for axis in AXES)) for name in OUTPUTS}

    with ProcessPoolExecutor(WORKERS) as pool:
        for count, ((i, j, nfz), values) in enumerate(zip(indices, pool.map(EngineProperties, points)), start=1):
            for name in OUTPUTS:
                data[name][i, j, :, nfz] = values[name]

            if count % 100 == 0 or count == len(points):
                print(f"  {count}/{len(points)}", flush=True)

    write_map(
        FILENAME,
        GROUP,
        axes=[(axis.name, axis.values, axis.units, axis.spacing) for axis in AXES],
        outputs=data,
        metadata={"fuel": FUEL, "oxidizer": OXIDIZER},
    )


if __name__ == "__main__":
    generate()
