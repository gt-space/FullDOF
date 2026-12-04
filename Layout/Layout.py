import CONFIGURATION as CONFIG
from Vehicle import (
    Vehicle,
    LAYOUT_MAP,
    DRY_MASS,
    WET_MASS,
    COPV_GAS_MASS,
    COPV_GAS_DENSITY,
    OX_TANK_ULLAGE_MASS,
    OX_TANK_ULLAGE_DENSITY,
    FUEL_TANK_ULLAGE_MASS,
    FUEL_TANK_ULLAGE_DENSITY,
    OX_TANK_LIQUID_MASS,
    OX_TANK_LIQUID_DENSITY,
    FUEL_TANK_LIQUID_MASS,
    FUEL_TANK_LIQUID_DENSITY,
    OX_TANK_LIQUID_VOLUME,
    FUEL_TANK_LIQUID_VOLUME,
    CG_WET_BODY,
    INERTIA_ABOUT_DRY_CG,
    INERTIA_ABOUT_WET_CG,
)

from .Distribution import Distribution
from .Inertia import Inertia



# ---- Dry Vehicle ---- #
dry_inertia = LAYOUT_MAP.read("vehicle/dry_inertia")



# ---- Fluid Distributions ---- #
COPVDistribution = Distribution(LAYOUT_MAP, CONFIG.COPV_GROUP)
OxDistribution = Distribution(LAYOUT_MAP, CONFIG.OX_TANK_GROUP)
FuelDistribution = Distribution(LAYOUT_MAP, CONFIG.FUEL_TANK_GROUP)


# ---- Vehicle Mass Properties ---- #
VehicleInertia = Inertia(
    f"{CONFIG.NAME} Inertia",
    Vehicle,
    fluids=[
        (
            COPVDistribution,
            COPV_GAS_MASS,
            COPV_GAS_DENSITY,
            0.0,
            0.0,
            0.0,
        ),
        (
            OxDistribution,
            OX_TANK_ULLAGE_MASS,
            OX_TANK_ULLAGE_DENSITY,
            OX_TANK_LIQUID_MASS,
            OX_TANK_LIQUID_DENSITY,
            OX_TANK_LIQUID_VOLUME,
        ),
        (
            FuelDistribution,
            FUEL_TANK_ULLAGE_MASS,
            FUEL_TANK_ULLAGE_DENSITY,
            FUEL_TANK_LIQUID_MASS,
            FUEL_TANK_LIQUID_DENSITY,
            FUEL_TANK_LIQUID_VOLUME,
        ),
    ],
    dry_mass=DRY_MASS,
    dry_inertia=dry_inertia,
    settling_direction=CONFIG.LIQUID_SETTLING_DIRECTION_BODY,
    wet_mass=WET_MASS,
    cg_wet_body=CG_WET_BODY,
    inertia_about_dry_cg=INERTIA_ABOUT_DRY_CG,
    inertia_about_wet_cg=INERTIA_ABOUT_WET_CG,
)
