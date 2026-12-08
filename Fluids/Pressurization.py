import fullplot as fplt
from fullflow import (
    CompressibleOrifice,
    Map,
    State,
    Volume,
)

import CONFIGURATION as CONFIG
from Vehicle import (
    Vehicle,
    COPV_VOLUME,
    COPV_PRESSURE,
    COPV_TEMPERATURE,
    COPV_GAS_MASS,
    COPV_GAS_DENSITY,
    OX_PRESSURANT_FLOW,
    FUEL_PRESSURANT_FLOW,
    OX_ULLAGE_PRESSURE,
    FUEL_ULLAGE_PRESSURE,
    OX_BANG_BANG_STATE,
    FUEL_BANG_BANG_STATE,
    OX_SWITCH_STATE,
    FUEL_SWITCH_STATE,
    OMV_STATE,
    FMV_STATE
)



# ---- Property Maps ---- #
COPVGas = Map.from_hdf5(
    "COPV Pressurant Gas", Vehicle, CONFIG.FLUIDS_MAP,
    group=CONFIG.PRESSURANT_GROUP,
    inputs={"pressure": COPV_PRESSURE, "temperature": COPV_TEMPERATURE},
)

COPV_GAS_DENSITY <<= COPVGas.density



# ---- Components ----#
COPV = Volume(
    "COPV",
    Vehicle,
    pressure=COPV_PRESSURE,
    temperature=COPV_TEMPERATURE,
    volume=COPV_VOLUME,
    density=COPV_GAS_DENSITY,
    internal_energy=COPVGas.internal_energy,
    enthalpy=COPVGas.enthalpy,
    energy_variable='temperature',
    mass=COPV_GAS_MASS,
)


OxLo = CompressibleOrifice(
    "Ox-Side Lo-Flow Orifice",
    Vehicle,
    upstream_total_pressure=COPV.pressure,
    upstream_total_temperature=COPV.temperature,
    downstream_pressure=OX_ULLAGE_PRESSURE,
    discharge_coefficient=OX_BANG_BANG_STATE * OMV_STATE,
    cross_sectional_area=CONFIG.OX_LO_FLOW_AREA,
    gas_constant=COPVGas.gas_constant,
    specific_heat_ratio=COPVGas.specific_heat_ratio,
    upstream_static_enthalpy=COPV.enthalpy,
    upstream_static_temperature=COPV.temperature,
)

FuelLo = CompressibleOrifice(
    "Fuel-Side Lo-Flow Orifice",
    Vehicle,
    upstream_total_pressure=COPV.pressure,
    upstream_total_temperature=COPV.temperature,
    downstream_pressure=FUEL_ULLAGE_PRESSURE,
    discharge_coefficient=FUEL_BANG_BANG_STATE * FMV_STATE,
    cross_sectional_area=CONFIG.FUEL_LO_FLOW_AREA,
    gas_constant=COPVGas.gas_constant,
    specific_heat_ratio=COPVGas.specific_heat_ratio,
    upstream_static_enthalpy=COPV.enthalpy,
    upstream_static_temperature=COPV.temperature,
)


OxHi = CompressibleOrifice(
    "Ox-Side Hi-Flow Orifice",
    Vehicle,
    upstream_total_pressure=COPV.pressure,
    upstream_total_temperature=COPV.temperature,
    downstream_pressure=OX_ULLAGE_PRESSURE,
    discharge_coefficient=OX_BANG_BANG_STATE * OX_SWITCH_STATE * OMV_STATE,
    cross_sectional_area=CONFIG.OX_HI_FLOW_AREA,
    gas_constant=COPVGas.gas_constant,
    specific_heat_ratio=COPVGas.specific_heat_ratio,
    upstream_static_enthalpy=COPV.enthalpy,
    upstream_static_temperature=COPV.temperature,
)

FuelHi = CompressibleOrifice(
    "Fuel-Side Hi-Flow Orifice",
    Vehicle,
    upstream_total_pressure=COPV.pressure,
    upstream_total_temperature=COPV.temperature,
    downstream_pressure=FUEL_ULLAGE_PRESSURE,
    discharge_coefficient=FUEL_BANG_BANG_STATE * FUEL_SWITCH_STATE * FMV_STATE,
    cross_sectional_area=CONFIG.FUEL_HI_FLOW_AREA,
    gas_constant=COPVGas.gas_constant,
    specific_heat_ratio=COPVGas.specific_heat_ratio,
    upstream_static_enthalpy=COPV.enthalpy,
    upstream_static_temperature=COPV.temperature,
)


COPV.mass_flow_out = (OxLo.mass_flow + FuelLo.mass_flow +
                      OxHi.mass_flow + FuelHi.mass_flow)


OX_PRESSURANT_FLOW <<= OxLo.mass_flow + OxHi.mass_flow
FUEL_PRESSURANT_FLOW <<= FuelLo.mass_flow + FuelHi.mass_flow

# Change this later
OX_PRESSURANT_TOTAL_ENTHALPY = (
    OxLo.mass_flow * OxLo.total_enthalpy
    + OxHi.mass_flow * OxHi.total_enthalpy
) / State.maximum(OX_PRESSURANT_FLOW, 1.0e-12)

FUEL_PRESSURANT_TOTAL_ENTHALPY = (
    FuelLo.mass_flow * FuelLo.total_enthalpy
    + FuelHi.mass_flow * FuelHi.total_enthalpy
) / State.maximum(FUEL_PRESSURANT_FLOW, 1.0e-12)
