import numpy as np
from scipy.constants import psi, liter, lbf, kilo, foot, degree

import fullplot as fplt
from fullflow import Network, State, StateArray

import CONFIGURATION as CONFIG


# ============================================================================
# Network and Geometry
# ============================================================================

# ---- Network ---- #
Vehicle = Network(f"{CONFIG.NAME}")

# ---- Vehicle Geometry ---- #
LAYOUT_MAP = fplt.open(CONFIG.LAYOUT_MAP)

COPV_VOLUME = float(LAYOUT_MAP.read(f"containers/{CONFIG.COPV_GROUP}/total_volume"))
OX_TANK_VOLUME = float(LAYOUT_MAP.read(f"containers/{CONFIG.OX_TANK_GROUP}/total_volume"))
FUEL_TANK_VOLUME = float(LAYOUT_MAP.read(f"containers/{CONFIG.FUEL_TANK_GROUP}/total_volume"))

NOZZLE_POSITION_BODY = np.asarray(LAYOUT_MAP.read("ports/nozzle_exit/position_body"), dtype=float)

if NOZZLE_POSITION_BODY.shape != (3,) or not np.all(np.isfinite(NOZZLE_POSITION_BODY)):
    raise ValueError("Invalid nozzle position in layout map")

if not np.isclose(np.linalg.norm(CONFIG.NOZZLE_DIRECTION_BODY), 1.0):
    raise ValueError("Initial nozzle direction must be a unit vector")

NOZZLE_DIRECTION_BODY = StateArray([State(v) for v in CONFIG.NOZZLE_DIRECTION_BODY])


# ============================================================================
# Dynamics
# ============================================================================

# ---- Inertial Frame: Position [m] ---- #
POSITION = StateArray.full((3,), 0.0)
X, Y, Z = POSITION  # East, North, Up (relative to launch pad)

ALTITUDE = State()
ALTITUDE <<= Z

# ---- Inertial Frame: Velocity [m/s] ---- #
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

# ---- Body Orientation ---- #
QUATERNION = StateArray([State(v) for v in (1.0, 0.0, 0.0, 0.0)])
Q0, Q1, Q2, Q3 = QUATERNION

# ---- Quaternion Derivative [1/s] ---- #
QUATERNION_RATE = StateArray([State() for _ in range(4)])
DQ0, DQ1, DQ2, DQ3 = QUATERNION_RATE

# ---- Body-to-Inertial Rotation ---- #
ROTATION_BODY_TO_INERTIAL = State(np.eye(3))

# ---- Body Frame: Angular Velocity [rad/s] ---- #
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


# ============================================================================
# Environment and Aerodynamics
# ============================================================================

# ---- Atmosphere ---- #
AMBIENT_PRESSURE = State()
AMBIENT_TEMPERATURE = State()
AMBIENT_DENSITY = State()

GRAVITY = State()

# ---- Wind Velocity [m/s] ---- #
WIND_VELOCITY = StateArray.full((3,), 0.0)
WIND_X, WIND_Y, WIND_Z = WIND_VELOCITY

# ---- Air-Relative Velocity: Inertial Frame [m/s] ---- #
AIR_RELATIVE_VELOCITY_INERTIAL = StateArray.full((3,), 0.0)
AIR_RELATIVE_VX, AIR_RELATIVE_VY, AIR_RELATIVE_VZ = AIR_RELATIVE_VELOCITY_INERTIAL

AIR_RELATIVE_VELOCITY_INERTIAL <<= VELOCITY - WIND_VELOCITY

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
LIQUID_SETTLING_DIRECTION_BODY = StateArray([State(v) for v in CONFIG.LIQUID_SETTLING_DIRECTION_BODY])

# ---- Liquid Surface Offsets [m] ---- #
OX_TANK_SURFACE_OFFSET = State()
FUEL_TANK_SURFACE_OFFSET = State()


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
Vehicle.track("X Position Inertial [km]", X / kilo)
Vehicle.track("Y Position Inertial [km]", Y / kilo)
Vehicle.track("Z Position Inertial [km]", Z / kilo)
Vehicle.track("Altitude [ft]", Z / foot)
Vehicle.track("Altitude [km]", Z / kilo)

# ---- Inertial Acceleration Tracks ---- #
Vehicle.track("Inertial Acceleration X [m/s2]", ACCELERATION[0])
Vehicle.track("Inertial Acceleration Y [m/s2]", ACCELERATION[1])
Vehicle.track("Inertial Acceleration Z [m/s2]", ACCELERATION[2])

# ---- Body Acceleration Tracks ---- #
Vehicle.track("Body Acceleration X [m/s2]", ACCELERATION_BODY[0])
Vehicle.track("Body Acceleration Y [m/s2]", ACCELERATION_BODY[1])
Vehicle.track("Body Acceleration Z [m/s2]", ACCELERATION_BODY[2])

# ---- Effective Acceleration Tracks ---- #
Vehicle.track("Effective Acceleration X [m/s2]", EFFECTIVE_ACCELERATION_BODY[0])
Vehicle.track("Effective Acceleration Y [m/s2]", EFFECTIVE_ACCELERATION_BODY[1])
Vehicle.track("Effective Acceleration Z [m/s2]", EFFECTIVE_ACCELERATION_BODY[2])

# ---- Body Orientation Tracks ---- #
Vehicle.track("Quaternion Q0", Q0)
Vehicle.track("Quaternion Q1", Q1)
Vehicle.track("Quaternion Q2", Q2)
Vehicle.track("Quaternion Q3", Q3)

# ---- Body Frame: Angular Velocity Tracks ---- #
Vehicle.track("Body Angular Velocity X [rad/s]", WX)
Vehicle.track("Body Angular Velocity Y [rad/s]", WY)
Vehicle.track("Body Angular Velocity Z [rad/s]", WZ)

# ---- Angular Acceleration Tracks ---- #
Vehicle.track("Angular Acceleration X [rad/s2]", ANGULAR_ACCELERATION[0])
Vehicle.track("Angular Acceleration Y [rad/s2]", ANGULAR_ACCELERATION[1])
Vehicle.track("Angular Acceleration Z [rad/s2]", ANGULAR_ACCELERATION[2])

# ---- Atmosphere Tracks ---- #
Vehicle.track("Ambient Pressure [psia]", AMBIENT_PRESSURE / psi)
Vehicle.track("Ambient Temperature [K]", AMBIENT_TEMPERATURE)
Vehicle.track("Ambient Density [kg/m3]", AMBIENT_DENSITY)
Vehicle.track("Gravity [m/s2]", GRAVITY)

# ---- Aerodynamic Tracks ---- #
Vehicle.track("Angle of Attack [deg]", ANGLE_OF_ATTACK / degree)
Vehicle.track("Sideslip Angle [deg]", SIDESLIP_ANGLE / degree)
Vehicle.track("Total AoA [deg]", TOTAL_ANGLE_OF_ATTACK / degree)
Vehicle.track("Wind X [m/s]", WIND_X)
Vehicle.track("Wind Y [m/s]", WIND_Y)
Vehicle.track("Wind Z [m/s]", WIND_Z)
Vehicle.track("Airspeed [m/s]", AIRSPEED)
Vehicle.track("Dynamic Pressure [psia]", DYNAMIC_PRESSURE / psi)

# ---- Mass Layout Tracks ---- #
Vehicle.track("Wet Mass [kg]", WET_MASS)
Vehicle.track("Wet CG X Body [m]", CG_WET_X)
Vehicle.track("Wet CG Y Body [m]", CG_WET_Y)
Vehicle.track("Wet CG Z Body [m]", CG_WET_Z)

# ---- Inertia Tracks ---- #
Vehicle.track("Inertia Tensor Dry CG [kg*m^2]", INERTIA_ABOUT_DRY_CG)
Vehicle.track("Inertia Tensor Wet CG [kg*m^2]", INERTIA_ABOUT_WET_CG)

# ---- Pressurization Tracks ---- #
Vehicle.track("COPV Pressure [psia]", COPV_PRESSURE / psi)
Vehicle.track("COPV Temperature [K]", COPV_TEMPERATURE)
Vehicle.track("Ox Pressurant Flow [kg/s]", OX_PRESSURANT_FLOW)
Vehicle.track("Fuel Pressurant Flow [kg/s]", FUEL_PRESSURANT_FLOW)

# ---- Pressure Control Tracks ---- #
Vehicle.track("Ox Bang Bang State", OX_BANG_BANG_STATE * OMV_STATE)
Vehicle.track("Fuel Bang Bang State", FUEL_BANG_BANG_STATE * FMV_STATE)
Vehicle.track("Ox Hi-Flow Switch State", OX_SWITCH_STATE)
Vehicle.track("Fuel Hi-Flow Switch State", FUEL_SWITCH_STATE)
Vehicle.track("Ox Relief State", OX_RELIEF_STATE)
Vehicle.track("Fuel Relief State", FUEL_RELIEF_STATE)

# ---- Oxidizer Tank Tracks ---- #
Vehicle.track("Ox Tank Pressure [psia]", OX_ULLAGE_PRESSURE / psi)
Vehicle.track("Ox Ullage Temperature [K]", OX_ULLAGE_TEMPERATURE)
Vehicle.track("Ox Tank Mass [kg]", OX_TANK_LIQUID_MASS)
Vehicle.track("Ox Liquid Volume [L]", OX_TANK_LIQUID_VOLUME / liter)

# ---- Fuel Tank Tracks ---- #
Vehicle.track("Fuel Tank Pressure [psia]", FUEL_ULLAGE_PRESSURE / psi)
Vehicle.track("Fuel Ullage Temperature [K]", FUEL_ULLAGE_TEMPERATURE)
Vehicle.track("Fuel Tank Mass [kg]", FUEL_TANK_LIQUID_MASS)
Vehicle.track("Fuel Liquid Volume [L]", FUEL_TANK_LIQUID_VOLUME / liter)

# ---- Main Valve & Shutdown Tracks ---- #
Vehicle.track("Ground Support Active", GROUND_SUPPORT_ACTIVE)
Vehicle.track("OMV State", OMV_STATE)
Vehicle.track("FMV State", FMV_STATE)
Vehicle.track("Shutdown Sequence", COMBUSTION_STATE)

# ---- Injector Tracks ---- #
Vehicle.track("Ox Manifold Pressure [psia]", OX_INJECTOR_MANIFOLD_PRESSURE / psi)
Vehicle.track("Fuel Manifold Pressure [psia]", FUEL_INJECTOR_MANIFOLD_PRESSURE / psi)
Vehicle.track("Ox Injector Mass Flow [kg/s]", OX_INJECTOR_MASS_FLOW)
Vehicle.track("Fuel Injector Mass Flow [kg/s]", FUEL_INJECTOR_MASS_FLOW)

# ---- Chamber & Nozzle Tracks ---- #
Vehicle.track("Chamber Pressure [psia]", CHAMBER_PRESSURE / psi)
Vehicle.track("Chamber Temperature [K]", CHAMBER_TEMPERATURE)
Vehicle.track("Mixture Ratio", MIXTURE_RATIO)
Vehicle.track("Nozzle Mass Flow [kg/s]", NOZZLE_MASS_FLOW)
Vehicle.track("Thrust [lbf]", THRUST / lbf)
