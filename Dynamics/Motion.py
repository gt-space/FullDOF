import numpy as np
import fullplot as fplt
from fullflow import State, StateArray

import CONFIGURATION as CONFIG
from Vehicle import (
    Vehicle,
    POSITION,
    VELOCITY,
    VELOCITY_BODY,
    QUATERNION,
    QUATERNION_RATE,
    ROTATION_BODY_TO_INERTIAL,
    ANGULAR_VELOCITY,
    LINEAR_MOMENTUM_BODY,
    ANGULAR_MOMENTUM_DRY_BODY,
    WET_MASS,
    FIRST_MOMENT_BODY,
    INERTIA_DRY_CG,
    CG_WET_BODY,
    FORCE_BODY,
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




# ---- Port Geometry ---- #
file = fplt.open(CONFIG.LAYOUT_MAP)

nozzle_position = np.asarray(
    file.read("ports/nozzle_exit/position_body"),
    dtype=float,
)

if nozzle_position.shape != (3,) or not np.all(np.isfinite(nozzle_position)):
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


# ---- Gravity ---- #
FZ_INERTIAL <<= -WET_MASS * GRAVITY
GRAVITY_BODY = ROTATION_BODY_TO_INERTIAL.T @ FORCE_INERTIAL



# ---- Thrust ---- #
THRUST_BODY = THRUST * NOZZLE_DIRECTION_BODY



# ---- Body Forces ---- #
FORCE_BODY <<= THRUST_BODY + GRAVITY_BODY



# ---- Body Moments ---- #
MOMENT_BODY <<= -THRUST_BODY.cross(nozzle_position) + CG_WET_BODY.cross(GRAVITY_BODY)


# ---- Momentum ---- #
VehicleMomentum = Kinetics(
    f"{CONFIG.NAME} Kinetics",
    Vehicle,
    mass=WET_MASS,
    first_moment=FIRST_MOMENT_BODY,
    inertia=INERTIA_DRY_CG,
    linear_momentum=LINEAR_MOMENTUM_BODY,
    angular_momentum=ANGULAR_MOMENTUM_DRY_BODY,
    force=FORCE_BODY,
    moment=MOMENT_BODY,
    velocity=VELOCITY_BODY,
    angular_velocity=ANGULAR_VELOCITY,
    ports=[
        (NOZZLE_MASS_FLOW, nozzle_position), # eventually add relief valves / RCS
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
)


# ---- Air-Relative Velocity ---- #
AIR_RELATIVE_VELOCITY_BODY <<= (
    ROTATION_BODY_TO_INERTIAL.T
    @ AIR_RELATIVE_VELOCITY_INERTIAL
)