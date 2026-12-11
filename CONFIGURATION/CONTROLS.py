from scipy.constants import (
    psi,
    degree,
    liter,
)

from .FLUIDS import OX_TANK_DESIGN_PRESSURE, FUEL_TANK_DESIGN_PRESSURE


# ---- Startup ---- #
MAIN_VALVE_OPEN_TIME    = 0.1
OMV_STATE               = 0.0
FMV_STATE               = 0.0


# ---- Shutdown ---- #
OX_SHUTDOWN_VOLUME      = 0.5 * liter
FUEL_SHUTDOWN_VOLUME    = 0.5 * liter
LOW_PROPELLANT_TRIGGERED = 0.0


# ---- Bang Bang ----#
OX_BANG_BANG_STATE      = 0.0
FUEL_BANG_BANG_STATE    = 0.0
OX_TANK_PRESSURE_SETPOINT   = OX_TANK_DESIGN_PRESSURE
FUEL_TANK_PRESSURE_SETPOINT = FUEL_TANK_DESIGN_PRESSURE
BANG_BANG_UPPER_LIMIT   = 2.0 * psi
BANG_BANG_LOWER_LIMIT   = 3.0 * psi

# ---- Switch Valves ---- #
OX_SWITCH_STATE         = 0.0
FUEL_SWITCH_STATE       = 0.0
FUEL_SWITCH_PRESSURE    = 2500.0 * psi
OX_SWITCH_PRESSURE      = 2500.0 * psi


# ---- Relief Valves ---- #
OX_RELIEF_STATE         = 0.0
FUEL_RELIEF_STATE       = 0.0


# ---- Canards ---- #
CANARD_DEFLECTION       = 0.0 * degree
