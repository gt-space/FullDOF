from fullflow import (
    State,
    StateArray,
    Balance,
    CompressibleOrifice,
    DischargeCoefficient,
    Map,
    Sequence,
    Volume,
)

import CONFIGURATION as CONFIG
from Vehicle import (
    Vehicle,
    OX_TANK_ULLAGE_MASS,
    FUEL_TANK_ULLAGE_MASS,
    OX_TANK_LIQUID_MASS,
    FUEL_TANK_LIQUID_MASS,
    OX_ULLAGE_PRESSURE,
    FUEL_ULLAGE_PRESSURE,
    OX_ULLAGE_TEMPERATURE,
    FUEL_ULLAGE_TEMPERATURE,
    OX_TANK_LIQUID_PRESSURE,
    FUEL_TANK_LIQUID_PRESSURE,
    OX_TANK_LIQUID_TEMPERATURE,
    FUEL_TANK_LIQUID_TEMPERATURE,
    OX_ULLAGE_VOLUME,
    FUEL_ULLAGE_VOLUME,
    OX_TANK_LIQUID_VOLUME,
    FUEL_TANK_LIQUID_VOLUME,
    OX_TANK_ULLAGE_DENSITY,
    FUEL_TANK_ULLAGE_DENSITY,
    OX_TANK_LIQUID_DENSITY,
    FUEL_TANK_LIQUID_DENSITY,
    OX_TANK_SURFACE_OFFSET,
    FUEL_TANK_SURFACE_OFFSET,
    OX_HEAD_PRESSURE,
    FUEL_HEAD_PRESSURE,
    LIQUID_SETTLING_DIRECTION_BODY,
    OX_RELIEF_STATE,
    FUEL_RELIEF_STATE,
    OMV_STATE,
    FMV_STATE,
    OX_INJECTOR_MANIFOLD_PRESSURE,
    FUEL_INJECTOR_MANIFOLD_PRESSURE,
    OX_SYSTEM_MASS_FLOW,
    FUEL_SYSTEM_MASS_FLOW,
    AMBIENT_PRESSURE,
    ACCELERATION,
    GRAVITY,
)
from .Pressurization import (
    OX_PRESSURANT_FLOW,
    FUEL_PRESSURANT_FLOW,
    OX_PRESSURANT_TOTAL_ENTHALPY,
    FUEL_PRESSURANT_TOTAL_ENTHALPY,
)
from .HeadPressure import HeadPressure


# ---- Property Maps ---- #
OxUllageGas = Map.from_hdf5(
    "Ox Tank Ullage", Vehicle, CONFIG.FLUIDS_MAP,
    group=CONFIG.PRESSURANT_GROUP,
    inputs={"pressure": OX_ULLAGE_PRESSURE, "temperature": OX_ULLAGE_TEMPERATURE},
)

FuelUllageGas = Map.from_hdf5(
    "Fuel Tank Ullage", Vehicle, CONFIG.FLUIDS_MAP,
    group=CONFIG.PRESSURANT_GROUP,
    inputs={"pressure": FUEL_ULLAGE_PRESSURE, "temperature": FUEL_ULLAGE_TEMPERATURE},
)

TankFuel = Map.from_hdf5(
    "Tank Fuel", Vehicle, CONFIG.FLUIDS_MAP,
    group=CONFIG.FUEL_GROUP,
    inputs={"pressure": FUEL_TANK_LIQUID_PRESSURE, "temperature": FUEL_TANK_LIQUID_TEMPERATURE},
)

TankOx = Map.from_hdf5(
    "Tank Ox", Vehicle, CONFIG.FLUIDS_MAP,
    group=CONFIG.OXIDIZER_GROUP,
    inputs={"pressure": OX_TANK_LIQUID_PRESSURE, "temperature": OX_TANK_LIQUID_TEMPERATURE},
)


OX_TANK_ULLAGE_DENSITY <<= OxUllageGas.density
FUEL_TANK_ULLAGE_DENSITY <<= FuelUllageGas.density

OX_TANK_LIQUID_DENSITY <<= TankOx.density
FUEL_TANK_LIQUID_DENSITY <<= TankFuel.density




# ---- Pressure Relief Logic ---- #
def PressureRelief(t, pressure, set_pressure):
    if pressure > set_pressure : return 1.0
    return 0.0

OxReliefCondition = Sequence(
    "Ox Relief Condition",
    Vehicle,
    target=OX_RELIEF_STATE,
    function=PressureRelief,
    inputs=[OX_ULLAGE_PRESSURE,
            CONFIG.OX_RELIEF_PRESSURE],
)

FuelReliefCondition = Sequence(
    "Fuel Relief Condition",
    Vehicle,
    target=FUEL_RELIEF_STATE,
    function=PressureRelief,
    inputs=[FUEL_ULLAGE_PRESSURE,
            CONFIG.FUEL_RELIEF_PRESSURE]
)


# ---- Pressurant Collapse ---- #
# Heat lost from the ullage to the propellant and walls, sized so the tank needs CF times the
# pressurant an adiabatic ullage at its current state would need (real gas):
#     Q = -(1 - 1/CF) * mdot * [(h_in - h) + cp / beta]
# h, cp, beta are ullage gas properties; reduces to -(1 - 1/CF) mdot cp T_in for an ideal gas.
# CF = 1 turns it off.
if CONFIG.OX_COLLAPSE_FACTOR < 1.0 or CONFIG.FUEL_COLLAPSE_FACTOR < 1.0:
    raise ValueError("Collapse factors must be >= 1")

OX_COLLAPSE_HEAT_RATE = State()
OX_COLLAPSE_HEAT_RATE <<= (
    -(1.0 - 1.0 / CONFIG.OX_COLLAPSE_FACTOR) * OX_PRESSURANT_FLOW
    * (
        OX_PRESSURANT_TOTAL_ENTHALPY - OxUllageGas.enthalpy
        + OxUllageGas.specific_heat_cp / OxUllageGas.thermal_expansion_coefficient
    )
)

FUEL_COLLAPSE_HEAT_RATE = State()
FUEL_COLLAPSE_HEAT_RATE <<= (
    -(1.0 - 1.0 / CONFIG.FUEL_COLLAPSE_FACTOR) * FUEL_PRESSURANT_FLOW
    * (
        FUEL_PRESSURANT_TOTAL_ENTHALPY - FuelUllageGas.enthalpy
        + FuelUllageGas.specific_heat_cp / FuelUllageGas.thermal_expansion_coefficient
    )
)



# ---- Components ---- #
OxUllage = Volume(
    "Ox Ullage",
    Vehicle,
    pressure=OX_ULLAGE_PRESSURE,
    temperature=OX_ULLAGE_TEMPERATURE,
    volume=OX_ULLAGE_VOLUME,
    density=OX_TANK_ULLAGE_DENSITY,
    internal_energy=OxUllageGas.internal_energy,
    enthalpy=OxUllageGas.enthalpy,
    energy_variable="temperature",
    mass_flow_in=OX_PRESSURANT_FLOW,
    total_enthalpy_in=OX_PRESSURANT_TOTAL_ENTHALPY,
    heat_rate=OX_COLLAPSE_HEAT_RATE,
    mass=OX_TANK_ULLAGE_MASS,
)


FuelUllage = Volume(
    "Fuel Ullage",
    Vehicle,
    pressure=FUEL_ULLAGE_PRESSURE,
    temperature=FUEL_ULLAGE_TEMPERATURE,
    volume=FUEL_ULLAGE_VOLUME,
    density=FUEL_TANK_ULLAGE_DENSITY,
    internal_energy=FuelUllageGas.internal_energy,
    enthalpy=FuelUllageGas.enthalpy,
    energy_variable="temperature",
    mass_flow_in=FUEL_PRESSURANT_FLOW,
    total_enthalpy_in=FUEL_PRESSURANT_TOTAL_ENTHALPY,
    heat_rate=FUEL_COLLAPSE_HEAT_RATE,
    mass=FUEL_TANK_ULLAGE_MASS,
)

# TODO(saaketh, 2027-02-01, !low): Add ox passthrough volume/inertia and head pressure point
OxTankLiquid = Volume(
    "Ox Tank Liquid Node",
    Vehicle,
    pressure=OX_TANK_LIQUID_PRESSURE,
    volume=OX_TANK_LIQUID_VOLUME,
    mass=OX_TANK_LIQUID_MASS,
    density=OX_TANK_LIQUID_DENSITY,
    mass_flow_out=OX_SYSTEM_MASS_FLOW,
)

# TODO(saaketh, 2027-02-01, !low): Add fuel main line volume/inertia and head pressure point
FuelTankLiquid = Volume(
    "Fuel Tank Liquid Node",
    Vehicle,
    pressure=FUEL_TANK_LIQUID_PRESSURE,
    volume=FUEL_TANK_LIQUID_VOLUME,
    mass=FUEL_TANK_LIQUID_MASS,
    density=FUEL_TANK_LIQUID_DENSITY,
    mass_flow_out=FUEL_SYSTEM_MASS_FLOW,
)

# What the liquid feels: acceleration minus gravity (only its magnitude is used).
EFFECTIVE_ACCELERATION = StateArray([State() for _ in range(3)])
EFFECTIVE_ACCELERATION <<= ACCELERATION - GRAVITY

# FIXME: Fix the dependency of head pressure on velocity.derivative
'''
# TODO(saaketh, 2027-02-01, !low): Get outlet coordinates from layout
OxHeadPressure = HeadPressure(
    "Ox Head Pressure",
    Vehicle,
    position_body=CONFIG.OX_TANK_OUTLET_POSITION_BODY,
    density=OX_TANK_LIQUID_DENSITY,
    settling_direction=LIQUID_SETTLING_DIRECTION_BODY,
    effective_acceleration=EFFECTIVE_ACCELERATION,
    surface_offset=OX_TANK_SURFACE_OFFSET,
    delta_pressure=OX_HEAD_PRESSURE,
)

# TODO(saaketh, 2027-02-01, !low): Get outlet coordinates from layout
FuelHeadPressure = HeadPressure(
    "Fuel Head Pressure",
    Vehicle,
    position_body=CONFIG.FUEL_TANK_OUTLET_POSITION_BODY,
    density=FUEL_TANK_LIQUID_DENSITY,
    settling_direction=LIQUID_SETTLING_DIRECTION_BODY,
    effective_acceleration=EFFECTIVE_ACCELERATION,
    surface_offset=FUEL_TANK_SURFACE_OFFSET,
    delta_pressure=FUEL_HEAD_PRESSURE,
)
'''

OxUllageBalance = Balance(
    "Ox Liquid Surface Pressure Balance",
    Vehicle,
    variable=OxTankLiquid.volume,
    function=OxTankLiquid.pressure - OxUllage.pressure,
)

FuelUllageBalance = Balance(
    "Fuel Liquid Surface Pressure Balance",
    Vehicle,
    variable=FuelTankLiquid.volume,
    function=FuelTankLiquid.pressure - FuelUllage.pressure,
)


OxRelief = CompressibleOrifice(
    "Ox Tank Relief Valve",
    Vehicle,
    upstream_total_pressure=OxUllage.pressure,
    upstream_total_temperature=OxUllage.temperature,
    downstream_pressure=AMBIENT_PRESSURE,
    discharge_coefficient=OX_RELIEF_STATE,
    cross_sectional_area=CONFIG.OX_RELIEF_CDA,
    gas_constant=OxUllageGas.gas_constant,
    specific_heat_ratio=OxUllageGas.specific_heat_ratio,
    mass_flow=OxUllage.mass_flow_out,
)

FuelRelief = CompressibleOrifice(
    "Fuel Tank Relief Valve",
    Vehicle,
    upstream_total_pressure=FuelUllage.pressure,
    upstream_total_temperature=FuelUllage.temperature,
    downstream_pressure=AMBIENT_PRESSURE,
    discharge_coefficient=FUEL_RELIEF_STATE,
    cross_sectional_area=CONFIG.FUEL_RELIEF_CDA,
    gas_constant=FuelUllageGas.gas_constant,
    specific_heat_ratio=FuelUllageGas.specific_heat_ratio,
    mass_flow=FuelUllage.mass_flow_out,
)


FuelSystem = DischargeCoefficient(
    "Fuel System CdA",
    Vehicle,
    upstream_pressure=FUEL_TANK_LIQUID_PRESSURE, # + FUEL_HEAD_PRESSURE,
    downstream_pressure=FUEL_INJECTOR_MANIFOLD_PRESSURE,
    density=TankFuel.density,
    discharge_coefficient=FMV_STATE,
    cross_sectional_area=CONFIG.FUEL_SYSTEM_CDA,
    mass_flow=FUEL_SYSTEM_MASS_FLOW,
)

OxSystem = DischargeCoefficient(
    "Ox System CdA",
    Vehicle,
    upstream_pressure=OX_TANK_LIQUID_PRESSURE, # + OX_HEAD_PRESSURE,
    downstream_pressure=OX_INJECTOR_MANIFOLD_PRESSURE,
    density=TankOx.density,
    discharge_coefficient=OMV_STATE,
    cross_sectional_area=CONFIG.OX_SYSTEM_CDA,
    mass_flow=OX_SYSTEM_MASS_FLOW,
)