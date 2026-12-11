from scipy.constants import (
    liter,
)
import fullplot as fplt
from fullflow import (
    Sensor,
    Sequence,
    State,
)

import CONFIGURATION as CONFIG
from Vehicle import (
    Vehicle,
    OMV_STATE,
    FMV_STATE,
    GROUND_SUPPORT_ACTIVE,
    OX_TANK_LIQUID_VOLUME,
    FUEL_TANK_LIQUID_VOLUME
)

OxLowLiquidLine = fplt.Trace(
    x=[0.0, CONFIG.T_FINAL],
    y=[CONFIG.OX_SHUTDOWN_VOLUME / liter] * 2,
    name="Ox Low Liquid",
    role="blueline",
)

FuelLowLiquidLine = fplt.Trace(
    x=[0.0, CONFIG.T_FINAL],
    y=[CONFIG.FUEL_SHUTDOWN_VOLUME / liter] * 2,
    name="Fuel Low Liquid",
    role="blueline",
)

OxLiquidSensor = Sensor(
    "Ox Liquid Volume Sensor", Vehicle,
    reading=OX_TANK_LIQUID_VOLUME / liter,
    conditions=OxLowLiquidLine,
)

FuelLiquidSensor = Sensor(
    "Fuel Liquid Volume Sensor", Vehicle,
    reading=FUEL_TANK_LIQUID_VOLUME / liter,
    conditions=FuelLowLiquidLine,
)

def LowPropellant(t, ox_volume, fuel_volume, triggered):
    """Locate the first reserve crossing without changing valve algebraics."""
    if (ox_volume <= CONFIG.OX_SHUTDOWN_VOLUME
            or fuel_volume <= CONFIG.FUEL_SHUTDOWN_VOLUME):
        return 1.0
    return triggered


# Just makes the solver check the region where valves could have closed.
# Doesn't actually close the valves itself
LOW_PROPELLANT_TRIGGERED = State(CONFIG.LOW_PROPELLANT_TRIGGERED)
LowPropellantEvent = Sequence(
    "Low Propellant Threshold",
    Vehicle,
    target=LOW_PROPELLANT_TRIGGERED,
    function=LowPropellant,
    inputs=[OX_TANK_LIQUID_VOLUME, FUEL_TANK_LIQUID_VOLUME, LOW_PROPELLANT_TRIGGERED],
    event=True,
)



# ---- Startup ---- #
if not 0.0 < CONFIG.MAIN_VALVE_OPEN_TIME < CONFIG.T_FINAL:
    raise ValueError("MAIN_VALVE_OPEN_TIME must be inside the transient interval")

OpenMainValves = fplt.Trace(
    x=[0.0, CONFIG.T_FINAL],
    y=[1.0, 1.0],
    name="Open Main Valves",
    role="command",
)

ReleaseGroundSupport = fplt.Trace(
    x=[0.0, CONFIG.T_FINAL],
    y=[0.0, 0.0],
    name="Release Ground Support",
    role="command",
)


# ---- Main Valve Shutdown ---- #
CloseMainValves = fplt.Trace(
    x=[0.0, CONFIG.T_FINAL],
    y=[0.0, 0.0],
    name="Close Main Valves",
    role="command",
)

MainValveSequence = Sequence("Main Valve Sequence", Vehicle)

MainValveSequence.command(FMV_STATE, OpenMainValves, condition=CONFIG.MAIN_VALVE_OPEN_TIME)
MainValveSequence.command(OMV_STATE, OpenMainValves, condition=CONFIG.MAIN_VALVE_OPEN_TIME)
MainValveSequence.command(GROUND_SUPPORT_ACTIVE, ReleaseGroundSupport, condition=CONFIG.MAIN_VALVE_OPEN_TIME)

# Register shutdown last so it overrides the startup commands.

MainValveSequence.command(FMV_STATE, CloseMainValves, condition=(OxLiquidSensor, "Ox Low Liquid"))
MainValveSequence.command(OMV_STATE, CloseMainValves, condition=(OxLiquidSensor, "Ox Low Liquid"))

MainValveSequence.command(FMV_STATE, CloseMainValves, condition=(FuelLiquidSensor, "Fuel Low Liquid"))
MainValveSequence.command(OMV_STATE, CloseMainValves, condition=(FuelLiquidSensor, "Fuel Low Liquid"))
