from .ENVIRONMENT import ATMOSPHERE_REALIZATIONS, WIND_REALIZATIONS


# ---- Campaign Settings ---- #

MONTE_CARLO_SAMPLES = 20  # Dispersed flights, plus run_000000 (nominal)
MONTE_CARLO_WORKERS = 4    # Use 1 to run in the current process
MONTE_CARLO_SEED    = 42
MONTE_CARLO_FILENAME = "Dispersion"  # Overwritten by each campaign


# ---- Dispersions ---- #
# Vehicle State name: (method, NumPy distribution, parameters...)
# Methods: offset, factor, absolute

DISPERSIONS = {
    "ETA_CSTAR": ("offset", "uniform", -0.01, 0.01),
    "ETA_CF":    ("offset", "uniform", -0.01, 0.01),
    "ATMOSPHERE_REALIZATION": ("absolute", "integers", 1, ATMOSPHERE_REALIZATIONS + 1),
    "WIND_REALIZATION": ("absolute", "integers", 1, WIND_REALIZATIONS + 1),
}


# ---- Scalar outputs from Vehicle.track() ---- #
# Choose initial, final, min, max, time_min, time_max or trace.
# Combine selections in a tuple, for example "Mach Number": ("max", "trace").

MONTE_CARLO_OUTPUTS = {
    "Altitude [km]":           "max",
    "Static Margin [cal]":     "trace",
    "Downrange [km]": "max",
}
