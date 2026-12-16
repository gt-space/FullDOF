import CONFIGURATION as CONFIG

from Vehicle import (
    Vehicle,
    LAYOUT_MAP,
    WET_MASS,
    FIRST_MOMENT_BODY,
    COPV_GAS_MASS,
    COPV_GAS_DENSITY,
    OX_TANK_ULLAGE_MASS,
    OX_TANK_ULLAGE_DENSITY,
    FUEL_TANK_ULLAGE_MASS,
    FUEL_TANK_ULLAGE_DENSITY,
    OX_TANK_LIQUID_DENSITY,
    FUEL_TANK_LIQUID_DENSITY,
    OX_TANK_LIQUID_VOLUME,
    FUEL_TANK_LIQUID_VOLUME,
    LIQUID_SETTLING_DIRECTION_BODY,
    OX_TANK_SURFACE_OFFSET,
    FUEL_TANK_SURFACE_OFFSET,
    CG_WET_BODY,
    INERTIA_ABOUT_DRY_CG,
    INERTIA_ABOUT_WET_CG,
)

from .FluidDistribution import FluidDistribution
from .Inertia import Inertia



# ---- Dry Vehicle ---- #
DRY_MASS = float(LAYOUT_MAP.read("vehicle/dry_mass"))
DRY_INERTIA = LAYOUT_MAP.read("vehicle/dry_inertia")



# ---- Fluid Distributions ---- #
COPVFluidDistribution = FluidDistribution(
    "COPV Fluid Distribution",
    Vehicle,
    file=LAYOUT_MAP,
    group=CONFIG.COPV_GROUP,
    liquid_volume=0.0,
    settling_direction=LIQUID_SETTLING_DIRECTION_BODY,
)

OxFluidDistribution = FluidDistribution(
    "Ox Fluid Distribution",
    Vehicle,
    file=LAYOUT_MAP,
    group=CONFIG.OX_TANK_GROUP,
    liquid_volume=OX_TANK_LIQUID_VOLUME,
    settling_direction=LIQUID_SETTLING_DIRECTION_BODY,
    surface_offset=OX_TANK_SURFACE_OFFSET,
)

FuelFluidDistribution = FluidDistribution(
    "Fuel Fluid Distribution",
    Vehicle,
    file=LAYOUT_MAP,
    group=CONFIG.FUEL_TANK_GROUP,
    liquid_volume=FUEL_TANK_LIQUID_VOLUME,
    settling_direction=LIQUID_SETTLING_DIRECTION_BODY,
    surface_offset=FUEL_TANK_SURFACE_OFFSET,
)



# ---- Vehicle Mass Properties ---- #
# Liquid mass is density times volume here. Reading it from the tank Volumes would link it to their
# flow rates, which depend on acceleration, and make a loop that has to be repeated until it settles.
VehicleInertia = Inertia(
    f"{CONFIG.NAME} Inertia",
    Vehicle,
    fluids=[
        (COPVFluidDistribution, COPV_GAS_MASS, COPV_GAS_DENSITY, 0.0, 0.0),
        (OxFluidDistribution, OX_TANK_ULLAGE_MASS, OX_TANK_ULLAGE_DENSITY, OX_TANK_LIQUID_DENSITY * OX_TANK_LIQUID_VOLUME, OX_TANK_LIQUID_DENSITY),
        (FuelFluidDistribution, FUEL_TANK_ULLAGE_MASS, FUEL_TANK_ULLAGE_DENSITY, FUEL_TANK_LIQUID_DENSITY * FUEL_TANK_LIQUID_VOLUME, FUEL_TANK_LIQUID_DENSITY),
    ],
    dry_mass=DRY_MASS,
    dry_inertia=DRY_INERTIA,
    wet_mass=WET_MASS,
    first_moment=FIRST_MOMENT_BODY,
    cg_wet_body=CG_WET_BODY,
    inertia_about_dry_cg=INERTIA_ABOUT_DRY_CG,
    inertia_about_wet_cg=INERTIA_ABOUT_WET_CG,
)
