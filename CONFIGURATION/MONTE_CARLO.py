from MonteCarlo import (
    Offset,
    Uniform,
)


from Vehicle import (
    ETA_CSTAR,
    ETA_CF,
)

# ---- Simulation Settings ---- #

SAMPLES     = 1000
WORKERS     = 4
SEED        = 42
HISTORY     = "summary"
FILENAME    = "Dispersion"
STATISTICS  = True


# ---- Uncertainties ---- #

UNCERTAINTIES = {
    "ETA_CSTAR": Offset(ETA_CSTAR, Uniform(-0.01, 0.01)),
    "ETA_CF": Offset(ETA_CF, Uniform(-0.01, 0.01)),
}
