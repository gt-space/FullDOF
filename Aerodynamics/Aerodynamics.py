import json

import numpy as np

import CONFIGURATION as CONFIG
from Vehicle import (
    Vehicle,
    LAYOUT_MAP,
    AERODYNAMICS_MAP,
    ANGULAR_VELOCITY,
    CG_WET_Z,
    COMBUSTION_STATE,
    AIR_RELATIVE_VELOCITY_BODY,
    AMBIENT_DENSITY,
    AMBIENT_SPEED_OF_SOUND,
    MACH_NUMBER,
    AIRSPEED,
    DYNAMIC_PRESSURE,
    ANGLE_OF_ATTACK,
    SIDESLIP_ANGLE,
    TOTAL_ANGLE_OF_ATTACK,
    AERODYNAMIC_FORCE_BODY,
    AERODYNAMIC_MOMENT_BODY,
    CENTER_OF_PRESSURE_Z,
    STATIC_MARGIN,
    AERODYNAMICS_OUT_OF_RANGE,
)
from .Freestream import Freestream
from .Airframe import Airframe


# ---- Layout Check ---- #
# The map holds a copy of every layout value it was generated from.
for path in json.loads(AERODYNAMICS_MAP.read("layout/paths")):
    layout, generated = LAYOUT_MAP.read(path), AERODYNAMICS_MAP.read(f"layout/{path}")
    if layout != generated and (isinstance(layout, (bytes, str)) or not np.isclose(layout, generated, rtol=1e-9, atol=0.0)):
        raise ValueError(f"The aerodynamics map was generated for {path} = {generated}, but the layout has {layout}. Regenerate it.")


# ---- Freestream Conditions ---- #
AIRSPEED <<= AIR_RELATIVE_VELOCITY_BODY.norm()
DYNAMIC_PRESSURE <<= 0.5 * AMBIENT_DENSITY * AIRSPEED**2


# ---- Freestream ---- #
VehicleFreestream = Freestream(
    "Vehicle Freestream",
    Vehicle,
    velocity_body=AIR_RELATIVE_VELOCITY_BODY,
    airspeed=AIRSPEED,
    speed_of_sound=AMBIENT_SPEED_OF_SOUND,
    mach_number=MACH_NUMBER,
    angle_of_attack=ANGLE_OF_ATTACK,
    sideslip_angle=SIDESLIP_ANGLE,
    total_angle_of_attack=TOTAL_ANGLE_OF_ATTACK,
)


# ---- Airframe Loads ---- #
VehicleAirframe = Airframe(
    "Vehicle Airframe",
    Vehicle,
    file=AERODYNAMICS_MAP,
    nose_tip_position=LAYOUT_MAP.read("geometry/features/airframe/nose_tip_position_body"),
    velocity_body=AIR_RELATIVE_VELOCITY_BODY,
    angular_velocity=ANGULAR_VELOCITY,
    airspeed=AIRSPEED,
    mach_number=MACH_NUMBER,
    dynamic_pressure=DYNAMIC_PRESSURE,
    power_on=COMBUSTION_STATE,
    drag_multiplier=CONFIG.DRAG_MULTIPLIER,
    force=AERODYNAMIC_FORCE_BODY,
    moment=AERODYNAMIC_MOMENT_BODY,
    center_of_pressure=CENTER_OF_PRESSURE_Z,
    out_of_range=AERODYNAMICS_OUT_OF_RANGE,
)


# ---- Static Stability ---- #
STATIC_MARGIN <<= (CG_WET_Z - CENTER_OF_PRESSURE_Z) / float(AERODYNAMICS_MAP.read("reference/diameter"))
