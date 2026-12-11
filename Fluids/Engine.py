from fullflow import (
    Balance,
    DischargeCoefficient,
    IsentropicNozzle,
    Map,
    State,
)

import CONFIGURATION as CONFIG
from Vehicle import (
    Vehicle,
    FLUIDS_MAP,
    COMBUSTION_STATE,
    OMV_STATE,
    FMV_STATE,
    OX_SYSTEM_MASS_FLOW,
    FUEL_SYSTEM_MASS_FLOW,
    OX_TANK_LIQUID_TEMPERATURE,
    FUEL_TANK_LIQUID_TEMPERATURE,
    OX_INJECTOR_MANIFOLD_PRESSURE,
    FUEL_INJECTOR_MANIFOLD_PRESSURE,
    CHAMBER_PRESSURE,
    AMBIENT_PRESSURE,
    MIXTURE_RATIO,
    CHAMBER_TEMPERATURE,
    NOZZLE_MASS_FLOW,
    OX_INJECTOR_MASS_FLOW,
    FUEL_INJECTOR_MASS_FLOW,
    THRUST,
)


# ---- Property Maps ---- #
ManifoldOx = Map.from_hdf5(
    "Manifold Ox", Vehicle, CONFIG.FLUIDS_MAP,
    group=CONFIG.OXIDIZER_GROUP,
    inputs={
        "pressure": (
            OMV_STATE * OX_INJECTOR_MANIFOLD_PRESSURE
            + (1.0 - OMV_STATE) * CONFIG.OX_INJECTOR_MANIFOLD_PRESSURE
        ),
        "temperature": OX_TANK_LIQUID_TEMPERATURE,
    },
)

ManifoldFuel = Map.from_hdf5(
    "Manifold Fuel", Vehicle, CONFIG.FLUIDS_MAP,
    group=CONFIG.FUEL_GROUP,
    inputs={
        "pressure": (
            FMV_STATE * FUEL_INJECTOR_MANIFOLD_PRESSURE
            + (1.0 - FMV_STATE) * CONFIG.FUEL_INJECTOR_MANIFOLD_PRESSURE
        ),
        "temperature": FUEL_TANK_LIQUID_TEMPERATURE,
    },
)


chamber_pressure_data = FLUIDS_MAP.read(f"{CONFIG.COMBUSTION_GROUP}/axes/chamber_pressure")
mixture_ratio_data = FLUIDS_MAP.read(f"{CONFIG.COMBUSTION_GROUP}/axes/mixture_ratio")

MAP_PC = CHAMBER_PRESSURE.clip(chamber_pressure_data.min(), chamber_pressure_data.max())
MAP_MR = MIXTURE_RATIO.clip(mixture_ratio_data.min(), mixture_ratio_data.max())

ChamberGas = Map.from_hdf5(
    "Combustion Chamber Gas",
    Vehicle,
    CONFIG.FLUIDS_MAP,
    group=CONFIG.COMBUSTION_GROUP,
    inputs={
        "chamber_pressure": MAP_PC,
        "mixture_ratio": MAP_MR,
    },
)




CHAMBER_TEMPERATURE <<= ChamberGas.temperature


# ---- Components ---- #
OxInjector = DischargeCoefficient(
    "Ox Injector Orifices",
    Vehicle,
    upstream_pressure=OX_INJECTOR_MANIFOLD_PRESSURE,
    downstream_pressure=CHAMBER_PRESSURE,
    density=ManifoldOx.density,
    discharge_coefficient=OMV_STATE,
    mass_flow=OX_INJECTOR_MASS_FLOW,
    cross_sectional_area=CONFIG.OX_INJECTOR_CDA
)

FuelInjector = DischargeCoefficient(
    "Fuel Injector Orifices",
    Vehicle,
    upstream_pressure=FUEL_INJECTOR_MANIFOLD_PRESSURE,
    downstream_pressure=CHAMBER_PRESSURE,
    density=ManifoldFuel.density,
    discharge_coefficient=FMV_STATE,
    mass_flow=FUEL_INJECTOR_MASS_FLOW,
    cross_sectional_area=CONFIG.FUEL_INJECTOR_CDA
)

MIXTURE_RATIO <<= COMBUSTION_STATE * OxInjector.mass_flow / State.maximum(FuelInjector.mass_flow, 1.0e-9)


OxManifold = Balance(
    "Ox Injector Manifold",
    Vehicle,
    variable=OX_INJECTOR_MANIFOLD_PRESSURE,
    function=(
        OMV_STATE * (OX_SYSTEM_MASS_FLOW - OxInjector.mass_flow)
        + (1.0 - OMV_STATE) * (OX_INJECTOR_MANIFOLD_PRESSURE - CHAMBER_PRESSURE)
    ),
)

FuelManifold = Balance(
    "Fuel Injector Manifold",
    Vehicle,
    variable=FUEL_INJECTOR_MANIFOLD_PRESSURE,
    function=(
        FMV_STATE * (FUEL_SYSTEM_MASS_FLOW - FuelInjector.mass_flow)
        + (1.0 - FMV_STATE) * (FUEL_INJECTOR_MANIFOLD_PRESSURE - CHAMBER_PRESSURE)
    ),
)

EFFECTIVE_THROAT_AREA = CONFIG.THROAT_AREA / CONFIG.ETA_CSTAR

Nozzle = IsentropicNozzle(
    "Nozzle",
    Vehicle,
    upstream_total_pressure=CHAMBER_PRESSURE,
    upstream_total_temperature=ChamberGas.temperature,
    ambient_pressure=AMBIENT_PRESSURE,
    specific_heat_ratio=ChamberGas.gamma,
    gas_constant=ChamberGas.gas_constant,
    throat_area=EFFECTIVE_THROAT_AREA,
    expansion_ratio=CONFIG.EXPANSION_RATIO,
)

NOZZLE_MASS_FLOW <<= COMBUSTION_STATE * Nozzle.mass_flow

Chamber = Balance(
    "Combustion Chamber",
    Vehicle,
    variable=CHAMBER_PRESSURE,
    function=(
        COMBUSTION_STATE * (OxInjector.mass_flow + FuelInjector.mass_flow - Nozzle.mass_flow)
        + (1.0 - COMBUSTION_STATE) * (CHAMBER_PRESSURE - AMBIENT_PRESSURE)
    ),
)

NOZZLE_EXIT_AREA = CONFIG.THROAT_AREA * CONFIG.EXPANSION_RATIO

THRUST <<= COMBUSTION_STATE * (
    CONFIG.ETA_CF * Nozzle.mass_flow * (Nozzle.exit_velocity * CONFIG.ETA_CSTAR)
    + (Nozzle.exit_static_pressure - AMBIENT_PRESSURE) * NOZZLE_EXIT_AREA
)
