from scipy.constants import (
    psi,
    degree,
    liter,
)


# ---- Startup ---- #
MAIN_VALVE_OPEN_TIME    = 0.1


# ---- Shutdown ---- #
OX_SHUTDOWN_VOLUME      = 0.5 * liter
FUEL_SHUTDOWN_VOLUME    = 0.5 * liter


# ---- Bang Bang ----#
OX_BANG_BANG_STATE      = 0.0
FUEL_BANG_BANG_STATE    = 0.0
BANG_BANG_UPPER_LIMIT   = 2.0 * psi
BANG_BANG_LOWER_LIMIT   = 3.0 * psi

# ---- Switch Valves ---- #
OX_SWITCH_STATE         = 0.0
FUEL_SWITCH_STATE       = 0.0
FUEL_SWITCH_PRESSURE    = 2500.0 * psi
OX_SWITCH_PRESSURE      = 2500.0 * psi


# ---- Canards ---- #
CANARD_DEFLECTION       = 0.0 * degree
