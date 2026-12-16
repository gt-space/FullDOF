from scipy.constants import (
    inch,
    atmosphere,
)


# ---- Injector ---- #
OX_INJECTOR_CDA         = 0.44347826996038603 * inch**2
FUEL_INJECTOR_CDA       = 0.23759267960333802 * inch**2

OX_INJECTOR_MANIFOLD_PRESSURE   = atmosphere
FUEL_INJECTOR_MANIFOLD_PRESSURE = atmosphere


# ---- Chamber ---- #
CHAMBER_PRESSURE        = atmosphere


# ---- Nozzle ---- #
THROAT_AREA             = 17.848175390806922 * inch**2
EXPANSION_RATIO         = 5.011522413650699

NFZ                     = 2     # 0: equilibrium, 1: frozen from the chamber, 2: frozen from the throat


# ---- Efficiencies ---- #
ETA_CSTAR               = 0.90
ETA_CF                  = 0.95
