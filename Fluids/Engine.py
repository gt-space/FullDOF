from scipy.constants import g
from fullflow import (
    Balance,
    Component,
    DischargeCoefficient,
    IsentropicNozzle,
    Map,
    Network,
    State,
)

import CONFIGURATION as CONFIG
from Vehicle import (
    Vehicle,
    ENGINE_MAP,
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
    THRUST_COEFFICIENT,
    CHARACTERISTIC_VELOCITY,
    SPECIFIC_IMPULSE,
    TOTAL_IMPULSE,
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


chamber_pressure_data = ENGINE_MAP.read(f"{CONFIG.ENGINE_GROUP}/axes/chamber_pressure")
mixture_ratio_data = ENGINE_MAP.read(f"{CONFIG.ENGINE_GROUP}/axes/mixture_ratio")

MAP_PC = CHAMBER_PRESSURE.clip(chamber_pressure_data.min(), chamber_pressure_data.max())
MAP_MR = MIXTURE_RATIO.clip(mixture_ratio_data.min(), mixture_ratio_data.max())

EngineProperties = Map.from_hdf5(
    "Engine Properties",
    Vehicle,
    CONFIG.ENGINE_MAP,
    group=CONFIG.ENGINE_GROUP,
    inputs={
        "chamber_pressure": MAP_PC,
        "mixture_ratio": MAP_MR,
        "expansion_ratio": State(CONFIG.EXPANSION_RATIO),
        "nfz": State(CONFIG.NFZ),
    },
)




CHAMBER_TEMPERATURE <<= EngineProperties.temperature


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

ETA_CSTAR = State(CONFIG.ETA_CSTAR)
ETA_CF = State(CONFIG.ETA_CF)

EFFECTIVE_THROAT_AREA = CONFIG.THROAT_AREA / ETA_CSTAR

Nozzle = IsentropicNozzle(
    "Nozzle",
    Vehicle,
    upstream_total_pressure=CHAMBER_PRESSURE,
    upstream_total_temperature=EngineProperties.temperature,
    ambient_pressure=AMBIENT_PRESSURE,
    specific_heat_ratio=EngineProperties.gamma,
    gas_constant=EngineProperties.gas_constant,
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


# ---- Performance ---- #
# The map's thrust coefficient is for matched exit pressure, so the pressure term is added here.
THRUST_COEFFICIENT <<= COMBUSTION_STATE * (
    ETA_CF * EngineProperties.thrust_coefficient
    + (EngineProperties.exit_pressure - AMBIENT_PRESSURE) / CHAMBER_PRESSURE * CONFIG.EXPANSION_RATIO
)

CHARACTERISTIC_VELOCITY <<= COMBUSTION_STATE * ETA_CSTAR * EngineProperties.characteristic_velocity

THRUST <<= THRUST_COEFFICIENT * CHAMBER_PRESSURE * CONFIG.THROAT_AREA

SPECIFIC_IMPULSE <<= THRUST / (State.maximum(NOZZLE_MASS_FLOW, 1.0e-9) * g)


# ---- Total Impulse ---- #
class TotalImpulse(Component):
    """Integrates thrust over time."""

    def __init__(
        self,
        name: str,
        network: Network,
        thrust: State,
        total_impulse: State,
    ):
        self.setup()

    @property
    def dynamics(self):
        return [(self.total_impulse, self.thrust)]


EngineImpulse = TotalImpulse(
    "Engine Total Impulse",
    Vehicle,
    thrust=THRUST,
    total_impulse=TOTAL_IMPULSE,
)
