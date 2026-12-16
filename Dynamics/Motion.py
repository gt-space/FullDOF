import numpy as np
from fullflow import (
    State,
    StateArray,
)

import CONFIGURATION as CONFIG
from Vehicle import (
    Vehicle,
    LAYOUT_MAP,
    BODY_AXIS,
    POSITION,
    VELOCITY,
    VELOCITY_BODY,
    ACCELERATION,
    ACCELERATION_BODY,
    QUATERNION,
    QUATERNION_RATE,
    ROTATION_BODY_TO_LAUNCH,
    EARTH_RATE_LAUNCH,
    ANGULAR_VELOCITY,
    ANGULAR_ACCELERATION,
    LINEAR_MOMENTUM_BODY,
    ANGULAR_MOMENTUM_DRY_BODY,
    WET_MASS,
    FIRST_MOMENT_BODY,
    INERTIA_ABOUT_DRY_CG,
    CG_WET_BODY,
    FORCE_BODY,
    GROUND_SUPPORT_ACTIVE,
    MOMENT_BODY,
    THRUST,
    GRAVITY,
    NOZZLE_MASS_FLOW,
    NOZZLE_DIRECTION_BODY,
    AIR_RELATIVE_VELOCITY_BODY,
    AIR_RELATIVE_VELOCITY_LAUNCH,
    AERODYNAMIC_FORCE_BODY,
    AERODYNAMIC_MOMENT_BODY,
)

from .Coriolis import Coriolis
from .Kinetics import Kinetics, Velocity
from .Kinematics import Kinematics, Orientation
from .Frames import quaternion_from_rail



# ---- Ports ---- #
NOZZLE_POSITION_BODY = np.asarray(LAYOUT_MAP.read("ports/nozzle_exit/position_body"), dtype=float)

if NOZZLE_POSITION_BODY.shape != (3,) or not np.all(np.isfinite(NOZZLE_POSITION_BODY)):
    raise ValueError("Invalid nozzle position in layout map")

if not np.isclose(np.linalg.norm(CONFIG.NOZZLE_DIRECTION_BODY), 1.0):
    raise ValueError("Initial nozzle direction must be a unit vector")

PORTS = [
    (NOZZLE_MASS_FLOW, NOZZLE_POSITION_BODY), # TODO(saaketh, +3m, !low): Eventually add relief valves / RCS.
]




# ---- Initial Orientation ---- #
QUATERNION.value = quaternion_from_rail(
    CONFIG.RAIL_INCLINATION,
    CONFIG.RAIL_HEADING,
    body_axis=BODY_AXIS,
)

VehicleOrientation = Orientation(
    f"{CONFIG.NAME} Orientation",
    Vehicle,
    quaternion=QUATERNION,
    rotation=ROTATION_BODY_TO_LAUNCH,
)


# ---- Gravity ---- #
WEIGHT_BODY = WET_MASS * (ROTATION_BODY_TO_LAUNCH.T @ GRAVITY)


# ---- Thrust ---- #
THRUST_BODY = THRUST * NOZZLE_DIRECTION_BODY



# ---- Coriolis ---- #
VehicleCoriolis = Coriolis(
    f"{CONFIG.NAME} Coriolis",
    Vehicle,
    earth_rate=EARTH_RATE_LAUNCH,
    rotation=ROTATION_BODY_TO_LAUNCH,
    linear_momentum=LINEAR_MOMENTUM_BODY,
    first_moment=FIRST_MOMENT_BODY,
    inertia=INERTIA_ABOUT_DRY_CG,
    velocity=VELOCITY_BODY,
    angular_velocity=ANGULAR_VELOCITY,
    force=StateArray.full((3,), 0.0),
    moment=StateArray.full((3,), 0.0),
)


# ---- Applied Body Loads ---- #
APPLIED_FORCE_BODY = THRUST_BODY + WEIGHT_BODY + AERODYNAMIC_FORCE_BODY + VehicleCoriolis.force
APPLIED_MOMENT_BODY = (
    -THRUST_BODY.cross(NOZZLE_POSITION_BODY)
    + CG_WET_BODY.cross(WEIGHT_BODY)
    + AERODYNAMIC_MOMENT_BODY
    + VehicleCoriolis.moment
)


# ---- Temporary Stationary Support ---- #
FORCE_BODY <<= (1.0 - GROUND_SUPPORT_ACTIVE) * APPLIED_FORCE_BODY
MOMENT_BODY <<= (1.0 - GROUND_SUPPORT_ACTIVE) * APPLIED_MOMENT_BODY




# ---- Momentum ---- #
VehicleVelocity = Velocity(
    f"{CONFIG.NAME} Velocity",
    Vehicle,
    mass=WET_MASS,
    first_moment=FIRST_MOMENT_BODY,
    inertia=INERTIA_ABOUT_DRY_CG,
    linear_momentum=LINEAR_MOMENTUM_BODY,
    angular_momentum=ANGULAR_MOMENTUM_DRY_BODY,
    velocity=VELOCITY_BODY,
    angular_velocity=ANGULAR_VELOCITY,
    ports=PORTS,
)

VehicleMomentum = Kinetics(
    f"{CONFIG.NAME} Kinetics",
    Vehicle,
    linear_momentum=LINEAR_MOMENTUM_BODY,
    angular_momentum=ANGULAR_MOMENTUM_DRY_BODY,
    force=FORCE_BODY,
    moment=MOMENT_BODY,
    velocity=VELOCITY_BODY,
    angular_velocity=ANGULAR_VELOCITY,
    linear_rate=StateArray([State() for _ in range(3)]),
    angular_rate=StateArray([State() for _ in range(3)]),
    ports=PORTS,
)

# ---- Launch-Frame Velocity ---- #
VELOCITY <<= ROTATION_BODY_TO_LAUNCH @ VELOCITY_BODY


# ---- Kinematics ---- #
VehicleKinematics = Kinematics(
    f"{CONFIG.NAME} Kinematics",
    Vehicle,
    position=POSITION,
    quaternion=QUATERNION,
    velocity_launch=VELOCITY,
    angular_velocity=ANGULAR_VELOCITY,
    quaternion_rate=QUATERNION_RATE,
)


# ---- Acceleration ---- #
ACCELERATION <<= VELOCITY.derivative
ANGULAR_ACCELERATION <<= ANGULAR_VELOCITY.derivative
ACCELERATION_BODY <<= ROTATION_BODY_TO_LAUNCH.T @ ACCELERATION


# ---- Air-Relative Velocity ---- #
AIR_RELATIVE_VELOCITY_BODY <<= (
    ROTATION_BODY_TO_LAUNCH.T
    @ AIR_RELATIVE_VELOCITY_LAUNCH
)