# ---- Campaign Settings ---- #

MONTE_CARLO_SAMPLES = 100  # Dispersed flights, plus run_000000 (nominal)
MONTE_CARLO_WORKERS = 4    # Use 1 to run in the current process
MONTE_CARLO_SEED    = 42
MONTE_CARLO_FILENAME = "Dispersion"  # Overwritten by each campaign


# ---- Dispersions ---- #
# Vehicle State name: (method, NumPy distribution, parameters...)
# Methods: offset, factor, absolute

DISPERSIONS = {
    "ETA_CSTAR": ("offset", "uniform", -0.01, 0.01),
    "ETA_CF":    ("offset", "uniform", -0.01, 0.01),
}


# ---- Scalar outputs from Vehicle.track() ---- #
# Choose initial, final, min, max, time_min, time_max or trace.
# Combine selections in a tuple, for example "Mach Number": ("max", "trace").

MONTE_CARLO_OUTPUTS = {
    "Altitude [km]":           "max",
    "Mach Number":             "max",
    "Dynamic Pressure [psia]": "max",
    "Wet Mass [kg]":           ("initial", "final"),
    "Ambient Temperature [K]": ("min", "max"),
}
