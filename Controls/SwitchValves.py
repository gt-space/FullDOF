from fullflow import (
    Sequence,
)

import CONFIGURATION as CONFIG
from Vehicle import (
    Vehicle,
    COPV_PRESSURE,
    OX_SWITCH_STATE,
    FUEL_SWITCH_STATE
)


def SwitchValves(t, pressure, switch_pressure):
    if pressure < switch_pressure: return 1.0
    return 0.0

OxSwitchCondition = Sequence(
    "Ox Switch Valve Condition",
    Vehicle,
    target=OX_SWITCH_STATE,
    function=SwitchValves,
    inputs=[COPV_PRESSURE,
            CONFIG.OX_SWITCH_PRESSURE],
    event=True
)

FuelSwitchCondition = Sequence(
    "Fuel Switch Valve Condition",
    Vehicle,
    target=FUEL_SWITCH_STATE,
    function=SwitchValves,
    inputs=[COPV_PRESSURE,
            CONFIG.FUEL_SWITCH_PRESSURE],
    event=True
)