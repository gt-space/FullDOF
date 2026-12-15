from Vehicle import (
    Vehicle,
    AIR_RELATIVE_VELOCITY_BODY,
    AMBIENT_DENSITY,
    AMBIENT_SPEED_OF_SOUND,
    AMBIENT_DYNAMIC_VISCOSITY,
    AMBIENT_MEAN_FREE_PATH,
    BODY_DIAMETER,
    MACH_NUMBER,
    REYNOLDS_NUMBER,
    KNUDSEN_NUMBER,
    AIRSPEED,
    DYNAMIC_PRESSURE,
    ANGLE_OF_ATTACK,
    SIDESLIP_ANGLE,
    TOTAL_ANGLE_OF_ATTACK,
)
from .Freestream import Freestream


# ---- Freestream Conditions ---- #
AIRSPEED <<= AIR_RELATIVE_VELOCITY_BODY.norm()
DYNAMIC_PRESSURE <<= 0.5 * AMBIENT_DENSITY * AIRSPEED**2


# ---- Freestream ---- #
VehicleFreestream = Freestream(
    "Vehicle Freestream",
    Vehicle,
    velocity_body=AIR_RELATIVE_VELOCITY_BODY,
    airspeed=AIRSPEED,
    density=AMBIENT_DENSITY,
    speed_of_sound=AMBIENT_SPEED_OF_SOUND,
    dynamic_viscosity=AMBIENT_DYNAMIC_VISCOSITY,
    mean_free_path=AMBIENT_MEAN_FREE_PATH,
    reference_length=BODY_DIAMETER,
    mach_number=MACH_NUMBER,
    reynolds_number=REYNOLDS_NUMBER,
    knudsen_number=KNUDSEN_NUMBER,
    angle_of_attack=ANGLE_OF_ATTACK,
    sideslip_angle=SIDESLIP_ANGLE,
    total_angle_of_attack=TOTAL_ANGLE_OF_ATTACK,
)
