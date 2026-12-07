import numpy as np

import CONFIGURATION as CONFIG
from Vehicle import (
    Vehicle,
    LAYOUT_MAP,
    POSITION,
    VELOCITY,
    VELOCITY_BODY,
    ACCELERATION,
    ACCELERATION_BODY,
    EFFECTIVE_ACCELERATION_BODY,
    QUATERNION,
    QUATERNION_RATE,
    ROTATION_BODY_TO_INERTIAL,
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
    FORCE_INERTIAL,
    MOMENT_BODY,
    FZ_INERTIAL,
    THRUST,
    GRAVITY,
    NOZZLE_MASS_FLOW,
    NOZZLE_DIRECTION_BODY,
    AIR_RELATIVE_VELOCITY_BODY,
    AIR_RELATIVE_VELOCITY_INERTIAL,
)

from .Kinetics import Kinetics
from .Kinematics import Kinematics
from .Frames import (
    quaternion_to_rotation_matrix,
    quaternion_from_rail,
)



# ---- Ports ---- #
NOZZLE_POSITION_BODY = np.asarray(LAYOUT_MAP.read("ports/nozzle_exit/position_body"), dtype=float)

if NOZZLE_POSITION_BODY.shape != (3,) or not np.all(np.isfinite(NOZZLE_POSITION_BODY)):
    raise ValueError("Invalid nozzle position in layout map")

if not np.isclose(np.linalg.norm(CONFIG.NOZZLE_DIRECTION_BODY), 1.0):
    raise ValueError("Initial nozzle direction must be a unit vector")




# ---- Initial Orientation ---- #
QUATERNION.value = quaternion_from_rail(
    CONFIG.RAIL_INCLINATION,
    CONFIG.RAIL_HEADING,
)

ROTATION_BODY_TO_INERTIAL <<= lambda: (
    quaternion_to_rotation_matrix(QUATERNION.value)
)


# ---- Inertial Forces ---- #
FZ_INERTIAL <<= -WET_MASS * GRAVITY


# ---- Gravity ---- #
WEIGHT_BODY = ROTATION_BODY_TO_INERTIAL.T @ FORCE_INERTIAL



# ---- Thrust ---- #
THRUST_BODY = THRUST * NOZZLE_DIRECTION_BODY



# ---- Applied Body Loads ---- #
APPLIED_FORCE_BODY = THRUST_BODY + WEIGHT_BODY
APPLIED_MOMENT_BODY = (
    -THRUST_BODY.cross(NOZZLE_POSITION_BODY)
    + CG_WET_BODY.cross(WEIGHT_BODY)
)


# ---- Temporary Stationary Support ---- #
# Not a contact or rail model. Cancel loads only before release.
SUPPORT_FORCE_BODY = -GROUND_SUPPORT_ACTIVE * APPLIED_FORCE_BODY
SUPPORT_MOMENT_BODY = -GROUND_SUPPORT_ACTIVE * APPLIED_MOMENT_BODY

FORCE_BODY <<= APPLIED_FORCE_BODY + SUPPORT_FORCE_BODY
MOMENT_BODY <<= APPLIED_MOMENT_BODY + SUPPORT_MOMENT_BODY




# ---- Momentum ---- #
VehicleMomentum = Kinetics(
    f"{CONFIG.NAME} Kinetics",
    Vehicle,
    mass=WET_MASS,
    first_moment=FIRST_MOMENT_BODY,
    inertia=INERTIA_ABOUT_DRY_CG,
    linear_momentum=LINEAR_MOMENTUM_BODY,
    angular_momentum=ANGULAR_MOMENTUM_DRY_BODY,
    force=FORCE_BODY,
    moment=MOMENT_BODY,
    velocity=VELOCITY_BODY,
    angular_velocity=ANGULAR_VELOCITY,
    ports=[
        (NOZZLE_MASS_FLOW, NOZZLE_POSITION_BODY), # eventually add relief valves / RCS
    ],
)

# ---- Inertial Velocity ---- #
VELOCITY <<= ROTATION_BODY_TO_INERTIAL @ VELOCITY_BODY


# ---- Kinematics ---- #
VehicleKinematics = Kinematics(
    f"{CONFIG.NAME} Kinematics",
    Vehicle,
    position=POSITION,
    quaternion=QUATERNION,
    velocity_inertial=VELOCITY,
    angular_velocity=ANGULAR_VELOCITY,
    quaternion_rate=QUATERNION_RATE,
    acceleration_inertial=ACCELERATION,
    angular_acceleration=ANGULAR_ACCELERATION,
)


# ---- Body Frame Acceleration ---- #
ACCELERATION_BODY <<= ROTATION_BODY_TO_INERTIAL.T @ ACCELERATION


# ---- Effective Acceleration ---- #
GRAVITY_INERTIAL = GRAVITY * np.array([0.0, 0.0, -1.0])

EFFECTIVE_ACCELERATION_BODY <<= (
    ROTATION_BODY_TO_INERTIAL.T @ GRAVITY_INERTIAL
    - ACCELERATION_BODY
)


# ---- Air-Relative Velocity ---- #
AIR_RELATIVE_VELOCITY_BODY <<= (
    ROTATION_BODY_TO_INERTIAL.T
    @ AIR_RELATIVE_VELOCITY_INERTIAL
)
