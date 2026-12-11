from fullflow import (
    Sequence,
)

import CONFIGURATION as CONFIG
from Vehicle import (
    Vehicle,
    OX_BANG_BANG_STATE,
    FUEL_BANG_BANG_STATE,
    OX_ULLAGE_PRESSURE,
    FUEL_ULLAGE_PRESSURE
)


def BangBang(t, pressure, bang_bang_state,
             set_pressure, upper_limit, lower_limit):
    if pressure > set_pressure + upper_limit: return 0.0
    if pressure < set_pressure - lower_limit: return 1.0
    return bang_bang_state


OxBangBang = Sequence(
    "Ox Bang Bang",
    Vehicle,
    target=OX_BANG_BANG_STATE,
    function=BangBang,
    inputs=[OX_ULLAGE_PRESSURE,
            OX_BANG_BANG_STATE,
            CONFIG.OX_TANK_PRESSURE_SETPOINT,
            CONFIG.BANG_BANG_UPPER_LIMIT,
            CONFIG.BANG_BANG_LOWER_LIMIT],
    #event=True
)

FuelBangBang = Sequence(
    "Fuel Bang Bang",
    Vehicle,
    target=FUEL_BANG_BANG_STATE,
    function=BangBang,
    inputs=[FUEL_ULLAGE_PRESSURE,
            FUEL_BANG_BANG_STATE,
            CONFIG.FUEL_TANK_PRESSURE_SETPOINT,
            CONFIG.BANG_BANG_UPPER_LIMIT,
            CONFIG.BANG_BANG_LOWER_LIMIT],
    #event=True
)