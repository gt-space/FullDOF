import numpy as np
from fullflow import (
    State,
    StateArray,
    Sequence,
)

import CONFIGURATION as CONFIG
from Vehicle import (
    Vehicle,
    LAYOUT_MAP,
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
    RAIL_ACTIVE,
    RAIL_FORCE_BODY,
    RAIL_MOMENT_BODY,
    OMV_STATE,
    FMV_STATE,
    MOMENT_BODY,
    THRUST,
    GRAVITY,
    NOZZLE_MASS_FLOW,
    NOZZLE_DIRECTION_BODY,
    AIR_RELATIVE_VELOCITY_BODY,
    AIR_RELATIVE_VELOCITY_LAUNCH,
)

from .Coriolis import Coriolis
from .Kinetics import Kinetics
from .Kinematics import Kinematics
from .Rail import (
    constraints,
    release_support,
    rail_exit,
)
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

ROTATION_BODY_TO_LAUNCH <<= lambda: (
    quaternion_to_rotation_matrix(QUATERNION.value)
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
APPLIED_FORCE_BODY = THRUST_BODY + WEIGHT_BODY + VehicleCoriolis.force
APPLIED_MOMENT_BODY = (
    -THRUST_BODY.cross(NOZZLE_POSITION_BODY)
    + CG_WET_BODY.cross(WEIGHT_BODY)
    + VehicleCoriolis.moment
)


# ---- Constraints ---- #
RAIL_ORIGIN = np.asarray(CONFIG.POSITION, dtype=float)
RAIL_DIRECTION = quaternion_to_rotation_matrix(QUATERNION.value)[:, 2]

CONSTRAINTS = State()
CONSTRAINTS <<= lambda: constraints(GROUND_SUPPORT_ACTIVE.value, RAIL_ACTIVE.value)

RAIL_DISTANCE = State()
RAIL_DISTANCE <<= lambda: float((POSITION.value - RAIL_ORIGIN) @ RAIL_DIRECTION)

ReleaseGroundSupport = Sequence(
    "Release Ground Support",
    Vehicle,
    target=GROUND_SUPPORT_ACTIVE,
    function=release_support,
    inputs=[APPLIED_FORCE_BODY[2], OMV_STATE, FMV_STATE, GROUND_SUPPORT_ACTIVE],
    event=True,
)

RailExit = Sequence(
    "Rail Exit",
    Vehicle,
    target=RAIL_ACTIVE,
    function=rail_exit,
    inputs=[RAIL_DISTANCE, CONFIG.RAIL_LENGTH, GROUND_SUPPORT_ACTIVE, RAIL_ACTIVE],
    event=True,
)

FORCE_BODY <<= APPLIED_FORCE_BODY + RAIL_FORCE_BODY
MOMENT_BODY <<= APPLIED_MOMENT_BODY + RAIL_MOMENT_BODY




# ---- Momentum ---- #
VehicleMomentum = Kinetics(
    f"{CONFIG.NAME} Kinetics",
    Vehicle,
    mass=WET_MASS,
    first_moment=FIRST_MOMENT_BODY,
    inertia=INERTIA_ABOUT_DRY_CG,
    linear_momentum=LINEAR_MOMENTUM_BODY,
    angular_momentum=ANGULAR_MOMENTUM_DRY_BODY,
    force=APPLIED_FORCE_BODY,
    moment=APPLIED_MOMENT_BODY,
    velocity=VELOCITY_BODY,
    angular_velocity=ANGULAR_VELOCITY,
    linear_rate=StateArray([State() for _ in range(3)]),
    angular_rate=StateArray([State() for _ in range(3)]),
    constraints=CONSTRAINTS,
    reaction_force=RAIL_FORCE_BODY,
    reaction_moment=RAIL_MOMENT_BODY,
    ports=[
        (NOZZLE_MASS_FLOW, NOZZLE_POSITION_BODY), # TODO(saaketh, +3m, !low): Eventually add relief valves / RCS.
    ],
)

# ---- Inertial Velocity ---- #
VELOCITY <<= ROTATION_BODY_TO_LAUNCH @ VELOCITY_BODY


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


# ---- Acceleration ---- #
ACCELERATION <<= VELOCITY.derivative
ANGULAR_ACCELERATION <<= ANGULAR_VELOCITY.derivative
ACCELERATION_BODY <<= ROTATION_BODY_TO_LAUNCH.T @ ACCELERATION


# ---- Air-Relative Velocity ---- #
AIR_RELATIVE_VELOCITY_BODY <<= (
    ROTATION_BODY_TO_LAUNCH.T
    @ AIR_RELATIVE_VELOCITY_LAUNCH
)