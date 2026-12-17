from Fluids.Engine import (
    ETA_CSTAR,
    ETA_CF,
)

from MonteCarlo import (
    Offset,
    Uniform,
)


# ---- Simulation Settings ---- #

SAMPLES     = 1000
WORKERS     = 4
SEED        = 42
HISTORY     = "summary"
FILENAME    = "Dispersion"
STATISTICS  = True


# ---- Uncertainties ---- #

# Illustrative uncertainty ranges in efficiency (absolute percentage points).
UNCERTAINTIES = {
    "Cstar Efficiency": Offset(ETA_CSTAR, Uniform(-0.01, 0.01)),
    "Cf Efficiency": Offset(ETA_CF, Uniform(-0.01, 0.01)),
}
