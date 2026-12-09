import numpy as np

import CONFIGURATION as CONFIG
from Environment import WGS84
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
    ROTATION_ENU_TO_INERTIAL,
    NOSE_DIRECTION_ENU,
    NOSE_ELEVATION,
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
    THRUST,
    GRAVITY_INERTIAL,
    NOZZLE_MASS_FLOW,
    NOZZLE_DIRECTION_BODY,
    AIR_RELATIVE_VELOCITY_BODY,
    AIR_RELATIVE_VELOCITY_INERTIAL,
    LIQUID_SETTLING_DIRECTION_BODY,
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




# ---- Initial Position: On the Pad (ECI = ECEF at Launch) ---- #
PAD_POSITION_INERTIAL = WGS84.geodetic_to_ecef(
    np.deg2rad(CONFIG.LATITUDE),
    np.deg2rad(CONFIG.LONGITUDE),
    CONFIG.ELEVATION,
)
POSITION.value = PAD_POSITION_INERTIAL


# ---- Initial Orientation ---- #
QUATERNION.value = quaternion_from_rail(
    CONFIG.RAIL_INCLINATION,
    CONFIG.RAIL_HEADING,
    CONFIG.LATITUDE,
    CONFIG.LONGITUDE,
)

ROTATION_BODY_TO_INERTIAL <<= lambda: (
    quaternion_to_rotation_matrix(QUATERNION.value)
)


# ---- Nose Direction ---- #
NOSE_DIRECTION_ENU <<= (
    ROTATION_ENU_TO_INERTIAL.T
    @ (ROTATION_BODY_TO_INERTIAL @ np.array([1.0, 0.0, 0.0]))
)
NOSE_ELEVATION <<= lambda: np.arcsin(np.clip(NOSE_DIRECTION_ENU.value[2], -1.0, 1.0))


# ---- Gravity ---- #
GRAVITY_BODY = ROTATION_BODY_TO_INERTIAL.T @ GRAVITY_INERTIAL

FORCE_INERTIAL <<= WET_MASS * GRAVITY_INERTIAL
WEIGHT_BODY = WET_MASS * GRAVITY_BODY


# ---- Thrust ---- #
THRUST_BODY = THRUST * NOZZLE_DIRECTION_BODY



# ---- Applied Body Loads ---- #
APPLIED_FORCE_BODY = THRUST_BODY + WEIGHT_BODY
APPLIED_MOMENT_BODY = (
    -THRUST_BODY.cross(NOZZLE_POSITION_BODY)
    + CG_WET_BODY.cross(WEIGHT_BODY)
)


# ---- Body Loads ---- #
# While GROUND_SUPPORT_ACTIVE is 1, Kinetics holds the vehicle on the pad.
FORCE_BODY <<= APPLIED_FORCE_BODY
MOMENT_BODY <<= APPLIED_MOMENT_BODY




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
    held=GROUND_SUPPORT_ACTIVE,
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


# ---- Acceleration ---- #
ACCELERATION_BODY <<= ROTATION_BODY_TO_INERTIAL.T @ ACCELERATION
EFFECTIVE_ACCELERATION_BODY <<= GRAVITY_BODY - ACCELERATION_BODY


# ---- Liquid Settling ---- #
"""ADD THIS SOON"""


# ---- Air-Relative Velocity ---- #
AIR_RELATIVE_VELOCITY_BODY <<= (
    ROTATION_BODY_TO_INERTIAL.T
    @ AIR_RELATIVE_VELOCITY_INERTIAL
)



# ---- Initial Momentum: Turning With the Earth on the Pad ---- #
def set_initial_momentum():
    """Set the body momenta of a vehicle at rest on the pad.

    "At rest" means moving with the Earth: inertial velocity omega x r and
    angular velocity omega. The momenta depend on the mass properties, so call
    this after the solver has resolved them, then initialize again.
    """
    rotation = ROTATION_BODY_TO_INERTIAL.value
    r = np.asarray(POSITION.value, dtype=float)

    v = rotation.T @ np.cross(WGS84.ANGULAR_VELOCITY, r)
    w = rotation.T @ WGS84.ANGULAR_VELOCITY

    m = float(WET_MASS.value)
    h = np.asarray(FIRST_MOMENT_BODY.value, dtype=float)
    inertia = np.asarray(INERTIA_ABOUT_DRY_CG.value, dtype=float)

    # Inverse of the velocity solve in Kinetics.
    LINEAR_MOMENTUM_BODY.value = m * v + np.cross(w, h)
    ANGULAR_MOMENTUM_DRY_BODY.value = np.cross(h, v) + inertia @ w
