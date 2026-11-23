from Vehicle import (
    Vehicle,
    AIR_RELATIVE_VELOCITY_BODY,
    AMBIENT_DENSITY,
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


# ---- Aerodynamic Angles ---- #
VehicleFreestream = Freestream(
    "Vehicle Freestream",
    Vehicle,
    velocity_body=AIR_RELATIVE_VELOCITY_BODY,
    airspeed=AIRSPEED,
    angle_of_attack=ANGLE_OF_ATTACK,
    sideslip_angle=SIDESLIP_ANGLE,
    total_angle_of_attack=TOTAL_ANGLE_OF_ATTACK,
)
