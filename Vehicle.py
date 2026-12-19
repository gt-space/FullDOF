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

BODY_AXIS = LAYOUT_MAP.read("geometry/features/airframe/axis_body")     # unit vector toward the nose



# ---- Aerodynamics Map ---- #
AERODYNAMICS_MAP = fplt.open(CONFIG.AERODYNAMICS_MAP)



# ---- Engine Map ---- #
ENGINE_MAP = fplt.open(CONFIG.ENGINE_MAP)



# ---- Terrain Map ---- #
TERRAIN_MAP = fplt.open(CONFIG.TERRAIN_MAP)



# ============================================================================
# Dynamics
# ============================================================================

# ---- Earth Rotation [rad/s] ---- #
EARTH_RATE_LAUNCH = StateArray.full((3,), 0.0)

# ---- Launch Frame: Position [m] ---- #
POSITION = StateArray([State(v) for v in CONFIG.POSITION])
X, Y, Z = POSITION  # East, North, Up (relative to launch pad)

POSITION_ECEF = StateArray.full((3,), 0.0)
POSITION_ECI = StateArray([State() for _ in range(3)])
LATITUDE = State(CONFIG.LATITUDE)
LONGITUDE = State(CONFIG.LONGITUDE)
ALTITUDE = State()
ALTITUDE_RATE = State()
TERRAIN_HEIGHT = State()
HEIGHT_ABOVE_TERRAIN = State()

# ---- Launch Frame: Velocity [m/s] ---- #
VELOCITY = StateArray([State() for _ in range(3)])
VX, VY, VZ = VELOCITY

# ---- Body Frame: Velocity [m/s] ---- #
VELOCITY_BODY = StateArray([State() for _ in range(3)])
VX_BODY, VY_BODY, VZ_BODY = VELOCITY_BODY

# ---- Launch Frame: Acceleration [m/s^2] ---- #
ACCELERATION = StateArray([State() for _ in range(3)])

# ---- Body Frame: Acceleration [m/s^2] ---- #
ACCELERATION_BODY = StateArray([State() for _ in range(3)])

# ---- Body Orientation (initialized from rail geometry) ---- #
QUATERNION = StateArray([State() for _ in range(4)])
Q0, Q1, Q2, Q3 = QUATERNION

# ---- Quaternion Derivative [1/s] ---- #
QUATERNION_RATE = StateArray([State() for _ in range(4)])
DQ0, DQ1, DQ2, DQ3 = QUATERNION_RATE

# ---- Body-to-Launch Rotation ---- #
ROTATION_BODY_TO_LAUNCH = State()

# ---- Body Frame: Angular Velocity [rad/s] ---- #
ANGULAR_VELOCITY = StateArray([State() for _ in range(3)])
WX, WY, WZ = ANGULAR_VELOCITY

# ---- Body Frame: Angular Acceleration [rad/s^2] ---- #
ANGULAR_ACCELERATION = StateArray([State() for _ in range(3)])

# ---- Ground Support ---- #
GROUND_SUPPORT_ACTIVE = State(CONFIG.GROUND_SUPPORT_ACTIVE)

# ---- Body Frame: Forces [N] ---- #
FORCE_BODY = StateArray([State() for _ in range(3)])
FX_BODY, FY_BODY, FZ_BODY = FORCE_BODY

# ---- Body Moments [N*m] ---- #
MOMENT_BODY = StateArray([State() for _ in range(3)])
MX_BODY, MY_BODY, MZ_BODY = MOMENT_BODY

# ---- Linear Momentum: Body Frame [kg*m/s] ---- #
LINEAR_MOMENTUM_BODY = StateArray([State(v) for v in CONFIG.LINEAR_MOMENTUM_BODY])
PX_BODY, PY_BODY, PZ_BODY = LINEAR_MOMENTUM_BODY

# ---- Angular Momentum About Dry CG [kg*m^2/s] ---- #
ANGULAR_MOMENTUM_DRY_BODY = StateArray([State(v) for v in CONFIG.ANGULAR_MOMENTUM_DRY_BODY])
HX_BODY, HY_BODY, HZ_BODY = ANGULAR_MOMENTUM_DRY_BODY


# ---- Nozzle Direction: Body Frame ---- #
NOZZLE_DIRECTION_BODY = StateArray([State(v) for v in CONFIG.NOZZLE_DIRECTION_BODY])


# ============================================================================
# Environment and Aerodynamics
# ============================================================================

# ---- Atmosphere ---- #
ATMOSPHERE_REALIZATION = State(float(CONFIG.ATMOSPHERE_REALIZATION))  # 0 = mean
WIND_REALIZATION = State(float(CONFIG.WIND_REALIZATION))  # 0 = mean

AMBIENT_PRESSURE = State()
AMBIENT_TEMPERATURE = State()
AMBIENT_DENSITY = State()
AMBIENT_SPEED_OF_SOUND = State()
AMBIENT_DYNAMIC_VISCOSITY = State()

GRAVITY = StateArray.full((3,), 0.0)

# ---- Wind Velocity [m/s] ---- #
WIND_VELOCITY = StateArray.full((3,), 0.0)
WIND_X, WIND_Y, WIND_Z = WIND_VELOCITY

# ---- Air-Relative Velocity: Launch Frame [m/s] ---- #
AIR_RELATIVE_VELOCITY_LAUNCH = StateArray([State() for _ in range(3)])
AIR_RELATIVE_VX, AIR_RELATIVE_VY, AIR_RELATIVE_VZ = AIR_RELATIVE_VELOCITY_LAUNCH

AIR_RELATIVE_VELOCITY_LAUNCH <<= VELOCITY - WIND_VELOCITY

# ---- Air-Relative Velocity: Body Frame [m/s] ---- #
AIR_RELATIVE_VELOCITY_BODY = StateArray([State() for _ in range(3)])
AIR_VX_BODY, AIR_VY_BODY, AIR_VZ_BODY = AIR_RELATIVE_VELOCITY_BODY

# ---- Aerodynamic Conditions ---- #
AIRSPEED = State()
DYNAMIC_PRESSURE = State()
MACH_NUMBER = State()

ANGLE_OF_ATTACK = State()
SIDESLIP_ANGLE = State()
TOTAL_ANGLE_OF_ATTACK = State()

# ---- Aerodynamic Force at Each Airframe Station: Body Frame, shape (stations, 3) [N] ---- #
AERODYNAMIC_LOAD_DISTRIBUTIONS_BODY = State()

# ---- Aerodynamic Loads: Body Frame, Moment About Dry CG [N, N*m] ---- #
AERODYNAMIC_FORCE_BODY = StateArray([State() for _ in range(3)])
AERODYNAMIC_MOMENT_BODY = StateArray([State() for _ in range(3)])

# ---- Static Stability (small angle of attack) ---- #
CENTER_OF_PRESSURE_BODY = StateArray([State() for _ in range(3)])
STATIC_MARGIN = State()


# ============================================================================
# Mass Properties and Fluid Distribution
# ============================================================================

# ---- Vehicle Mass Properties ---- #
WET_MASS = State()
FIRST_MOMENT_BODY = StateArray([State() for _ in range(3)])

# ---- Center of Gravity: Body Frame [m] ---- #
CG_DRY_BODY = StateArray.full((3,), 0.0)

CG_WET_BODY = StateArray([State() for _ in range(3)])
CG_WET_X, CG_WET_Y, CG_WET_Z = CG_WET_BODY

# ---- Inertia Tensors [kg*m^2] ---- #
INERTIA_ABOUT_DRY_CG = State()
INERTIA_ABOUT_WET_CG = State()

# ---- Liquid Settling: Body Frame ---- #
# TODO(saaketh, 2027-02-01, !low): Replace with a per-tank dynamic slosh model.
LIQUID_SETTLING_DIRECTION_BODY = StateArray([State(v) for v in (-1.0, 0.0, 0.0)])

# ---- Liquid Surface Offsets [m] ---- #
OX_TANK_SURFACE_OFFSET = State() # TODO(saaketh): Revisit when editing settling direction/slosh.
FUEL_TANK_SURFACE_OFFSET = State() # TODO(saaketh): Revisit when editing settling direction/slosh.


# ---- Head Pressure [Pa] ---- #
OX_HEAD_PRESSURE = State()
FUEL_HEAD_PRESSURE = State()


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

OX_SWITCH_STATE = State()
FUEL_SWITCH_STATE = State()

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
OX_RELIEF_STATE = State()
FUEL_RELIEF_STATE = State()

# Feed System Mass Flow
OX_SYSTEM_MASS_FLOW = State()
FUEL_SYSTEM_MASS_FLOW = State()

# ---- Main Valves ---- #
FMV_STATE = State(CONFIG.FMV_STATE)
OMV_STATE = State(CONFIG.OMV_STATE)

COMBUSTION_STATE = FMV_STATE * OMV_STATE

# ---- Injector ---- #
OX_INJECTOR_MANIFOLD_PRESSURE = State(CONFIG.OX_INJECTOR_MANIFOLD_PRESSURE)
FUEL_INJECTOR_MANIFOLD_PRESSURE = State(CONFIG.FUEL_INJECTOR_MANIFOLD_PRESSURE)

# ---- Chamber & Nozzle ---- #
CHAMBER_PRESSURE = State(CONFIG.CHAMBER_PRESSURE)
MIXTURE_RATIO = State()
CHAMBER_TEMPERATURE = State()
NOZZLE_MASS_FLOW = State()
OX_INJECTOR_MASS_FLOW = State()
FUEL_INJECTOR_MASS_FLOW = State()

# ---- Engine Performance (delivered, including efficiencies) ---- #
ETA_CSTAR = State(CONFIG.ETA_CSTAR)
ETA_CF = State(CONFIG.ETA_CF)
THRUST = State()
THRUST_COEFFICIENT = State()
CHARACTERISTIC_VELOCITY = State()
SPECIFIC_IMPULSE = State()
TOTAL_IMPULSE = State(0.0)


# ============================================================================
# Tracks
# ============================================================================


# ---- Kinematics Tracks ---- #
Vehicle.track("Position Launch [km]", POSITION / kilo)
Vehicle.track("Downrange [km]", (POSITION[0] ** 2 + POSITION[1] ** 2) ** 0.5 / kilo)
Vehicle.track("Velocity Launch [m/s]", VELOCITY)
Vehicle.track("Velocity Body [m/s]", VELOCITY_BODY)

Vehicle.track("Altitude [ft]", ALTITUDE / foot)
Vehicle.track("Altitude [km]", ALTITUDE / kilo)
Vehicle.track("Altitude Rate [m/s]", ALTITUDE_RATE)
Vehicle.track("Position ECEF [km]", POSITION_ECEF / kilo)
Vehicle.track("Position ECI [km]", POSITION_ECI / kilo)
Vehicle.track("Latitude [deg]", LATITUDE)
Vehicle.track("Longitude [deg]", LONGITUDE)
Vehicle.track("Terrain Height [m]", TERRAIN_HEIGHT)
Vehicle.track("Height Above Terrain [m]", HEIGHT_ABOVE_TERRAIN)

# ---- Acceleration Tracks ---- #
Vehicle.track("Acceleration Launch [m/s2]", ACCELERATION)
Vehicle.track("Acceleration Body [m/s2]", ACCELERATION_BODY)

# ---- Orientation Tracks ---- #
Vehicle.track("Quaternion", QUATERNION)

# ---- Angular Kinematics Tracks ---- #
Vehicle.track("Angular Velocity Body [rad/s]", ANGULAR_VELOCITY)
Vehicle.track("Angular Acceleration Body [rad/s2]", ANGULAR_ACCELERATION)

# ---- Atmosphere Tracks ---- #
Vehicle.track("Ambient Pressure [psia]", AMBIENT_PRESSURE / psi)
Vehicle.track("Ambient Temperature [K]", AMBIENT_TEMPERATURE)
Vehicle.track("Ambient Density [kg/m3]", AMBIENT_DENSITY)
Vehicle.track("Ambient Speed of Sound [m/s]", AMBIENT_SPEED_OF_SOUND)
Vehicle.track("Ambient Dynamic Viscosity [Pa*s]", AMBIENT_DYNAMIC_VISCOSITY)
Vehicle.track("Gravity [m/s2]", GRAVITY)

# ---- Aerodynamic Tracks ---- #
Vehicle.track("Angle of Attack [deg]", ANGLE_OF_ATTACK / degree)
Vehicle.track("Sideslip Angle [deg]", SIDESLIP_ANGLE / degree)
Vehicle.track("Total AoA [deg]", TOTAL_ANGLE_OF_ATTACK / degree)
Vehicle.track("Wind Velocity Launch [m/s]", WIND_VELOCITY)
Vehicle.track("Airspeed [m/s]", AIRSPEED)
Vehicle.track("Dynamic Pressure [psia]", DYNAMIC_PRESSURE / psi)
Vehicle.track("Mach Number", MACH_NUMBER)
Vehicle.track("Aerodynamic Force Body [N]", AERODYNAMIC_FORCE_BODY)
Vehicle.track("Aerodynamic Moment Body [N*m]", AERODYNAMIC_MOMENT_BODY)
Vehicle.track("Aerodynamic Load Distributions Body [N]", AERODYNAMIC_LOAD_DISTRIBUTIONS_BODY)
Vehicle.track("Center of Pressure Body [m]", CENTER_OF_PRESSURE_BODY)
Vehicle.track("Static Margin [cal]", STATIC_MARGIN)

# ---- Liquid Settling Tracks ---- #
Vehicle.track("Liquid Settling Direction Body", LIQUID_SETTLING_DIRECTION_BODY)

# ---- Mass Properties Tracks ---- #
Vehicle.track("Wet Mass [kg]", WET_MASS)
Vehicle.track("Wet CG Body [m]", CG_WET_BODY)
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

# ---- Engine Performance Tracks ---- #
Vehicle.track("Thrust [lbf]", THRUST / lbf)
Vehicle.track("Thrust Coefficient", THRUST_COEFFICIENT)
Vehicle.track("Characteristic Velocity [m/s]", CHARACTERISTIC_VELOCITY)
Vehicle.track("Specific Impulse [s]", SPECIFIC_IMPULSE)
Vehicle.track("Total Impulse [lbf*s]", TOTAL_IMPULSE / lbf)
