from MonteCarlo import (
    Offset,
    Uniform,
)


from Vehicle import (
    ETA_CSTAR,
    ETA_CF,
)

# ---- Simulation Settings ---- #

SAMPLES     = 3
WORKERS     = 4
SEED        = 42
FILENAME    = "Dispersion"
STATISTICS  = True


# ---- Uncertainties ---- #

UNCERTAINTIES = {
    "ETA_CSTAR": Offset(ETA_CSTAR, Uniform(-0.01, 0.01)),
    "ETA_CF": Offset(ETA_CF, Uniform(-0.01, 0.01)),
}


# ---- Scalar outputs from Vehicle.track() ---- #
# Select initial, final, min, max, time_min or time_max, individually or as a tuple.

MONTE_CARLO_OUTPUTS = {
    "Altitude [km]":           "max",
    "Mach Number":             "max",
    "Dynamic Pressure [psia]": "max",
    "Wet Mass [kg]":           ("initial", "final"),
    "Ambient Temperature [K]": ("min", "max"),
}
