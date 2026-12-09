import numpy as np
from scipy.constants import (
    psi,
    liter,
    lbf,
    kilo,
    foot,
    degree,
)

import fullplot as fplt
from fullflow import (
    Network,
    State,
    StateArray,
)

import CONFIGURATION as CONFIG


# ============================================================================
# Network and Maps
# ============================================================================

# ---- Network ---- #
Vehicle = Network(f"{CONFIG.NAME}")





# ---- Layout Map ---- #
LAYOUT_MAP = fplt.open(CONFIG.LAYOUT_MAP)

COPV_VOLUME = float(LAYOUT_MAP.read(f"containers/{CONFIG.COPV_GROUP}/total_volume"))
OX_TANK_VOLUME = float(LAYOUT_MAP.read(f"containers/{CONFIG.OX_TANK_GROUP}/total_volume"))
FUEL_TANK_VOLUME = float(LAYOUT_MAP.read(f"containers/{CONFIG.FUEL_TANK_GROUP}/total_volume"))



# ---- Fluid Map ---- #
FLUIDS_MAP = fplt.open(CONFIG.FLUIDS_MAP)



# ============================================================================
# Dynamics
# ============================================================================
#
# Inertial frame: ECI. Origin at Earth's centre, +Z along the spin axis,
# +X through the prime meridian at launch (t = 0). See Environment/WGS84.py.
#
# Body frame: origin at the dry CG. +X out of the nose (roll axis); +Y and +Z
# lateral, right-handed. On the rail, +Y is horizontal and 90 deg clockwise
# from the rail heading and +Z points downrange and down. In other words, the
# body starts at yaw = rail heading, pitch = rail inclination, roll = 0 from
# local North-East-Down.

# ---- Inertial Frame (ECI): Position [m] ---- #
POSITION = StateArray.full((3,), 0.0)
X, Y, Z = POSITION

# ---- Inertial Frame (ECI): Velocity [m/s] ---- #
VELOCITY = StateArray.full((3,), 0.0)
VX, VY, VZ = VELOCITY

# ---- Body Frame: Velocity [m/s] ---- #
VELOCITY_BODY = StateArray.full((3,), 0.0)
VX_BODY, VY_BODY, VZ_BODY = VELOCITY_BODY

# ---- Inertial Frame: Acceleration [m/s^2] ---- #
ACCELERATION = StateArray.full((3,), 0.0)

# ---- Body Frame: Acceleration [m/s^2] ---- #
ACCELERATION_BODY = StateArray.full((3,), 0.0)

# ---- Body Frame: Effective Acceleration [m/s^2] ---- #
EFFECTIVE_ACCELERATION_BODY = StateArray.full((3,), 0.0)

# ---- Body Orientation: Body to ECI, Scalar First ---- #
QUATERNION = StateArray([State(v) for v in (1.0, 0.0, 0.0, 0.0)])
Q0, Q1, Q2, Q3 = QUATERNION

# ---- Quaternion Derivative [1/s] ---- #
QUATERNION_RATE = StateArray.full((4,), 0.0)
DQ0, DQ1, DQ2, DQ3 = QUATERNION_RATE

# ---- Body-to-Inertial Rotation ---- #
ROTATION_BODY_TO_INERTIAL = State(np.eye(3))

# ---- Nose (Body +X) in Local East-North-Up ---- #
NOSE_DIRECTION_ENU = StateArray.full((3,), 0.0)
NOSE_ELEVATION = State()

# ---- Body Frame: Angular Velocity Relative to ECI [rad/s] ---- #
ANGULAR_VELOCITY = StateArray.full((3,), 0.0)
WX, WY, WZ = ANGULAR_VELOCITY

# ---- Body Frame: Angular Acceleration [rad/s^2] ---- #
ANGULAR_ACCELERATION = StateArray.full((3,), 0.0)

# ---- Ground Support ---- #
GROUND_SUPPORT_ACTIVE = State(1.0)

# ---- Inertial Frame: Forces [N] ---- #
FORCE_INERTIAL = StateArray.full((3,), 0.0)
FX_INERTIAL, FY_INERTIAL, FZ_INERTIAL = FORCE_INERTIAL

# ---- Body Frame: Forces [N] ---- #
FORCE_BODY = StateArray.full((3,), 0.0)
FX_BODY, FY_BODY, FZ_BODY = FORCE_BODY

# ---- Body Moments [N*m] ---- #
MOMENT_BODY = StateArray.full((3,), 0.0)
MX_BODY, MY_BODY, MZ_BODY = MOMENT_BODY

# ---- Linear Momentum: Body Frame [kg*m/s] ---- #
LINEAR_MOMENTUM_BODY = StateArray.full((3,), 0.0)
PX_BODY, PY_BODY, PZ_BODY = LINEAR_MOMENTUM_BODY

# ---- Angular Momentum About Dry CG [kg*m^2/s] ---- #
ANGULAR_MOMENTUM_DRY_BODY = StateArray.full((3,), 0.0)
HX_BODY, HY_BODY, HZ_BODY = ANGULAR_MOMENTUM_DRY_BODY


# ---- Nozzle Direction: Body Frame ---- #
NOZZLE_DIRECTION_BODY = StateArray([State(v) for v in CONFIG.NOZZLE_DIRECTION_BODY])


# ============================================================================
# Earth, Environment and Aerodynamics
# ============================================================================

# ---- Earth-Fixed Frame (ECEF) ---- #
ROTATION_ECEF_TO_INERTIAL = State(np.eye(3))
POSITION_ECEF = StateArray.full((3,), 0.0)

# ---- Geodetic Position: WGS84 [rad, rad, m] ---- #
GEODETIC_LATITUDE = State()
GEODETIC_LONGITUDE = State()
GEODETIC_HEIGHT = State()

# ---- Altitude Above the Launch Pad [m] ---- #
ALTITUDE = State()

# ---- Local East-North-Up Frame Below the Vehicle ---- #
ROTATION_ENU_TO_INERTIAL = State(np.eye(3))

# ---- Position Relative to the Pad, in the Pad's East-North-Up Frame [m] ---- #
POSITION_PAD_ENU = StateArray.full((3,), 0.0)

# ---- Velocity Relative to the Ground [m/s] ---- #
VELOCITY_GROUND_INERTIAL = StateArray.full((3,), 0.0)
VELOCITY_GROUND_ENU = StateArray.full((3,), 0.0)

# ---- Gravitation: ECI [m/s^2] ---- #
GRAVITY_INERTIAL = StateArray.full((3,), 0.0)
GRAVITY = State()

# ---- Atmosphere ---- #
AMBIENT_PRESSURE = State()
AMBIENT_TEMPERATURE = State()
AMBIENT_DENSITY = State()

# ---- Wind Velocity: Local East-North-Up [m/s] ---- #
WIND_VELOCITY = StateArray.full((3,), 0.0)
WIND_X, WIND_Y, WIND_Z = WIND_VELOCITY

# ---- Air-Relative Velocity: Inertial Frame [m/s] ---- #
AIR_RELATIVE_VELOCITY_INERTIAL = StateArray.full((3,), 0.0)
AIR_RELATIVE_VX, AIR_RELATIVE_VY, AIR_RELATIVE_VZ = AIR_RELATIVE_VELOCITY_INERTIAL

AIR_RELATIVE_VELOCITY_INERTIAL <<= (
    VELOCITY_GROUND_INERTIAL
    - ROTATION_ENU_TO_INERTIAL @ WIND_VELOCITY
)

# ---- Air-Relative Velocity: Body Frame [m/s] ---- #
AIR_RELATIVE_VELOCITY_BODY = StateArray.full((3,), 0.0)
AIR_VX_BODY, AIR_VY_BODY, AIR_VZ_BODY = AIR_RELATIVE_VELOCITY_BODY

# ---- Aerodynamic Conditions ---- #
AIRSPEED = State()
DYNAMIC_PRESSURE = State()

ANGLE_OF_ATTACK = State()
SIDESLIP_ANGLE = State()
TOTAL_ANGLE_OF_ATTACK = State()


# ============================================================================
# Mass Properties and Fluid Distribution
# ============================================================================

# ---- Vehicle Mass Properties ---- #
WET_MASS = State()
FIRST_MOMENT_BODY = State(np.zeros(3))

# ---- Center of Gravity: Body Frame [m] ---- #
CG_DRY_BODY = StateArray.full((3,), 0.0)

CG_WET_BODY = StateArray.full((3,), 0.0)
CG_WET_X, CG_WET_Y, CG_WET_Z = CG_WET_BODY

# ---- Inertia Tensors [kg*m^2] ---- #
INERTIA_ABOUT_DRY_CG = State()
INERTIA_ABOUT_WET_CG = State()

# ---- Liquid Settling: Body Frame ---- #
LIQUID_SETTLING_DIRECTION_BODY = StateArray([State(v) for v in [-1.0, 0.0, 0.0]]) # Change later

# ---- Liquid Surface Offsets [m] ---- #
OX_TANK_SURFACE_OFFSET = State() # change later
FUEL_TANK_SURFACE_OFFSET = State() # change later


# ============================================================================
# Fluid Systems and Controls
# ============================================================================

# ---- Pressurization System ---- #
COPV_PRESSURE = State(CONFIG.COPV_PRESSURE)
COPV_TEMPERATURE = State(CONFIG.COPV_TEMPERATURE)

COPV_GAS_MASS = State()
COPV_GAS_DENSITY = State()

# ---- Bang Bang Logic ---- #
OX_BANG_BANG_STATE = State(CONFIG.OX_BANG_BANG_STATE)
FUEL_BANG_BANG_STATE = State(CONFIG.FUEL_BANG_BANG_STATE)

OX_SWITCH_STATE = State(CONFIG.OX_SWITCH_STATE)
FUEL_SWITCH_STATE = State(CONFIG.FUEL_SWITCH_STATE)

OX_PRESSURANT_FLOW = State()
FUEL_PRESSURANT_FLOW = State()

# ---- Tank Fluids ---- #
# Ullage Pressure and Temperature
OX_ULLAGE_PRESSURE = State(CONFIG.OX_TANK_PRESSURE)
FUEL_ULLAGE_PRESSURE = State(CONFIG.FUEL_TANK_PRESSURE)

OX_ULLAGE_TEMPERATURE = State(CONFIG.OX_ULLAGE_TEMPERATURE)
FUEL_ULLAGE_TEMPERATURE = State(CONFIG.FUEL_ULLAGE_TEMPERATURE)

# Liquid Pressure, Temperature and Volume
OX_TANK_LIQUID_PRESSURE = State(CONFIG.OX_TANK_PRESSURE)
FUEL_TANK_LIQUID_PRESSURE = State(CONFIG.FUEL_TANK_PRESSURE)

OX_TANK_LIQUID_TEMPERATURE = State(CONFIG.OX_TANK_TEMPERATURE)  # constant
FUEL_TANK_LIQUID_TEMPERATURE = State(CONFIG.FUEL_TANK_TEMPERATURE)  # constant

OX_TANK_LIQUID_VOLUME = State(CONFIG.OX_TANK_LIQUID_VOLUME)
FUEL_TANK_LIQUID_VOLUME = State(CONFIG.FUEL_TANK_LIQUID_VOLUME)

# Tank Head Pressures 
OX_TANK_HEAD_PRESSURE = State()
FUEL_TANK_HEAD_PRESSURE = State()

# Phase Masses and Densities
OX_TANK_ULLAGE_MASS = State()
OX_TANK_ULLAGE_DENSITY = State()
FUEL_TANK_ULLAGE_MASS = State()
FUEL_TANK_ULLAGE_DENSITY = State()

OX_TANK_LIQUID_MASS = State()
OX_TANK_LIQUID_DENSITY = State()
FUEL_TANK_LIQUID_MASS = State()
FUEL_TANK_LIQUID_DENSITY = State()

# Ullage Volumes
OX_ULLAGE_VOLUME = OX_TANK_VOLUME - OX_TANK_LIQUID_VOLUME
FUEL_ULLAGE_VOLUME = FUEL_TANK_VOLUME - FUEL_TANK_LIQUID_VOLUME

# Relief Valves
OX_RELIEF_STATE = State(0.0)
FUEL_RELIEF_STATE = State(0.0)

# Feed System Mass Flow
OX_SYSTEM_MASS_FLOW = State()
FUEL_SYSTEM_MASS_FLOW = State()

# ---- Main Valves ---- #
FMV_STATE = State(0.0)
OMV_STATE = State(0.0)

COMBUSTION_STATE = FMV_STATE * OMV_STATE

# ---- Injector ---- #
OX_INJECTOR_MANIFOLD_PRESSURE = State(CONFIG.AMBIENT_PRESSURE)
FUEL_INJECTOR_MANIFOLD_PRESSURE = State(CONFIG.AMBIENT_PRESSURE)

# ---- Chamber & Nozzle ---- #
CHAMBER_PRESSURE = State(CONFIG.AMBIENT_PRESSURE)
MIXTURE_RATIO = State()
CHAMBER_TEMPERATURE = State()
NOZZLE_MASS_FLOW = State()
OX_INJECTOR_MASS_FLOW = State()
FUEL_INJECTOR_MASS_FLOW = State()
THRUST = State()


# ============================================================================
# Tracks
# ============================================================================


# ---- Kinematics Tracks ---- #
Vehicle.track("Position ECI [km]", POSITION / kilo)
Vehicle.track("Velocity ECI [m/s]", VELOCITY)
Vehicle.track("Velocity Body [m/s]", VELOCITY_BODY)

# ---- Earth-Relative Tracks ---- #
Vehicle.track("Position Pad ENU [km]", POSITION_PAD_ENU / kilo)
Vehicle.track("Ground Velocity ENU [m/s]", VELOCITY_GROUND_ENU)
Vehicle.track("Latitude [deg]", GEODETIC_LATITUDE / degree)
Vehicle.track("Longitude [deg]", GEODETIC_LONGITUDE / degree)

Vehicle.track("Altitude [ft]", ALTITUDE / foot)
Vehicle.track("Altitude [km]", ALTITUDE / kilo)

# ---- Acceleration Tracks ---- #
Vehicle.track("Acceleration ECI [m/s2]", ACCELERATION)
Vehicle.track("Acceleration Body [m/s2]", ACCELERATION_BODY)
Vehicle.track("Effective Acceleration Body [m/s2]", EFFECTIVE_ACCELERATION_BODY)

# ---- Orientation Tracks ---- #
Vehicle.track("Quaternion Body to ECI", QUATERNION)
Vehicle.track("Nose Direction ENU", NOSE_DIRECTION_ENU)
Vehicle.track("Nose Elevation [deg]", NOSE_ELEVATION / degree)

# ---- Angular Kinematics Tracks ---- #
Vehicle.track("Angular Velocity Body [rad/s]", ANGULAR_VELOCITY)
Vehicle.track("Angular Acceleration Body [rad/s2]", ANGULAR_ACCELERATION)

# ---- Atmosphere Tracks ---- #
Vehicle.track("Ambient Pressure [psia]", AMBIENT_PRESSURE / psi)
Vehicle.track("Ambient Temperature [K]", AMBIENT_TEMPERATURE)
Vehicle.track("Ambient Density [kg/m3]", AMBIENT_DENSITY)
Vehicle.track("Gravity [m/s2]", GRAVITY)

# ---- Aerodynamic Tracks ---- #
Vehicle.track("Angle of Attack [deg]", ANGLE_OF_ATTACK / degree)
Vehicle.track("Sideslip Angle [deg]", SIDESLIP_ANGLE / degree)
Vehicle.track("Total AoA [deg]", TOTAL_ANGLE_OF_ATTACK / degree)
Vehicle.track("Wind Velocity ENU [m/s]", WIND_VELOCITY)
Vehicle.track("Airspeed [m/s]", AIRSPEED)
Vehicle.track("Dynamic Pressure [psia]", DYNAMIC_PRESSURE / psi)

# ---- Liquid Settling Tracks ---- #
Vehicle.track("Liquid Settling Direction Body", LIQUID_SETTLING_DIRECTION_BODY)

# ---- Mass Properties Tracks ---- #
Vehicle.track("Wet Mass [kg]", WET_MASS)
Vehicle.track("Wet CG Body [m]", CG_WET_BODY)
Vehicle.track("Inertia Tensor Dry CG [kg*m^2]", INERTIA_ABOUT_DRY_CG)
Vehicle.track("Inertia Tensor Wet CG [kg*m^2]", INERTIA_ABOUT_WET_CG)
