# FullDOF Glossary

This reference describes the simulation symbols and their roles. Internal values use SI units unless noted. A tracked value is explicitly exported by `Vehicle.track()` when running with `history="tracked"`; an untracked value may still be required by the solver.

## Conventions

- **Launch frame (L):** Earth-fixed Cartesian frame with origin at the pad, X east, Y north, Z up at the pad. Its axes remain fixed relative to Earth; terrain curves below the tangent plane.
- **ECEF (E):** Earth-centered, Earth-fixed Cartesian frame. Used for Earth geometry and gravity, not independently integrated.
- **Body frame (B):** vehicle-fixed, right-handed axes with origin at dry CG and +X toward the nose. Rotation about X is roll.
- **ECI:** Earth-centered inertial frame with ECEF's origin and +Z axis. It does not rotate, and lines up with ECEF at launch (t = 0). Calculated for output only, not integrated.
- **Altitude:** WGS84 ellipsoidal height. Height above terrain subtracts terrain height, not launch-frame Z.
- **State:** FullFlow state object, which may hold a scalar or a matrix. A declaration alone does not imply a differential state.
- **StateArray:** collection of FullFlow states, used for vectors and quaternion components.
- **Expression:** derived FullFlow algebraic expression, not an independently initialized state.
- **Component:** network object that evaluates states or provides governing equations. `evaluate_states()` supplies algebraic values; `dynamics` defines differential pairs where present.

## Vehicle symbols

Source: [Vehicle.py](../Vehicle.py). Track names below reflect the current code.

### Dynamics and environment

| Symbol | Type | Description | Track(s) |
|---|---|---|---|
| `POSITION` | StateArray | Dry-CG reference position in pad-fixed ENU [m]. | Position Launch [km] |
| `POSITION_ECEF` | StateArray | Earth-centered, Earth-fixed position [m]. | Position ECEF [km] |
| `POSITION_ECI` | StateArray | Earth-centered inertial position [m]. | Position ECI [km] |
| `LATITUDE` | State | Geodetic latitude [deg]. | Latitude [deg] |
| `LONGITUDE` | State | Geodetic longitude [deg]. | Longitude [deg] |
| `ALTITUDE` | State | WGS84 ellipsoidal height [m]. | Altitude [ft]; Altitude [km] |
| `ALTITUDE_RATE` | State | Rate of WGS84 ellipsoidal height [m/s]. | Altitude Rate [m/s] |
| `TERRAIN_HEIGHT` | State | Terrain height above ellipsoid [m]. | Terrain Height [m] |
| `HEIGHT_ABOVE_TERRAIN` | State | Altitude minus local terrain height [m]. | Height Above Terrain [m] |
| `VELOCITY` | StateArray | Launch-frame translational velocity [m/s]. | Velocity Launch [m/s] |
| `VELOCITY_BODY` | StateArray | Translational velocity in body axes [m/s]. | Velocity Body [m/s] |
| `ACCELERATION` | StateArray | Launch-frame coordinate acceleration [m/s²]. | Acceleration Launch [m/s2] |
| `ACCELERATION_BODY` | StateArray | Coordinate acceleration resolved in body axes [m/s²]. | Acceleration Body [m/s2] |
| `QUATERNION` | StateArray | Body-to-launch attitude quaternion (scalar first). | Quaternion |
| `QUATERNION_RATE` | StateArray | Quaternion time derivative [1/s]. | — |
| `ROTATION_BODY_TO_LAUNCH` | State | 3×3 body-to-launch direction cosine matrix. | — |
| `ANGULAR_VELOCITY` | StateArray | Body-resolved angular rate relative to integration frame [rad/s]. | Angular Velocity Body [rad/s] |
| `ANGULAR_ACCELERATION` | StateArray | Time derivative of body angular velocity [rad/s²]. | Angular Acceleration Body [rad/s2] |
| `GROUND_SUPPORT_ACTIVE` | State | Temporary stationary support switch. | Ground Support Active |
| `FORCE_BODY` | StateArray | Net applied body-axis force after support gating [N]. | — |
| `MOMENT_BODY` | StateArray | Applied moment about dry CG after support gating [N·m]. | — |
| `LINEAR_MOMENTUM_BODY` | StateArray | Body-resolved linear momentum [kg·m/s]. | — |
| `ANGULAR_MOMENTUM_DRY_BODY` | StateArray | Body-resolved angular momentum about dry CG [kg·m²/s]. | — |
| `NOZZLE_DIRECTION_BODY` | StateArray | Unit vector of thrust direction in body axes. | — |
| `AMBIENT_PRESSURE` | State | Atmospheric pressure [Pa]. | Ambient Pressure [psia] |
| `AMBIENT_TEMPERATURE` | State | Atmospheric temperature [K]. | Ambient Temperature [K] |
| `AMBIENT_DENSITY` | State | Atmospheric mass density [kg/m³]. | Ambient Density [kg/m3] |
| `AMBIENT_SPEED_OF_SOUND` | State | Mapped speed of sound from pressure, density and neutral-species heat capacity ratio [m/s]. | Ambient Speed of Sound [m/s] |
| `GRAVITY` | StateArray | Effective gravity (J2 plus centrifugal) in launch axes [m/s²]. | Gravity [m/s2] |
| `WIND_VELOCITY` | StateArray | Wind in launch axes [m/s]; currently zero. | Wind Velocity Launch [m/s] |
| `AIR_RELATIVE_VELOCITY_LAUNCH` | StateArray | Vehicle velocity minus wind, launch axes [m/s]. | — |
| `AIR_RELATIVE_VELOCITY_BODY` | StateArray | Air-relative velocity in body axes [m/s]. | — |
| `AIRSPEED` | State | Magnitude of air-relative velocity [m/s]. | Airspeed [m/s] |
| `DYNAMIC_PRESSURE` | State | Half density times airspeed squared [Pa]. | Dynamic Pressure [psia] |
| `MACH_NUMBER` | State | Airspeed divided by speed of sound. | Mach Number |
| `ANGLE_OF_ATTACK` | State | Body flow angle [rad]. | Angle of Attack [deg] |
| `SIDESLIP_ANGLE` | State | Body sideslip angle [rad]. | Sideslip Angle [deg] |
| `TOTAL_ANGLE_OF_ATTACK` | State | Total off-axis flow angle [rad]. | Total AoA [deg] |
| `AERODYNAMIC_FORCE_BODY` | StateArray | Aerodynamic force in body axes [N]. | Aerodynamic Force Body [N] |
| `AERODYNAMIC_MOMENT_BODY` | StateArray | Aerodynamic moment about dry CG [N·m]. | Aerodynamic Moment Body [N*m] |
| `AERODYNAMIC_LOAD_DISTRIBUTIONS_BODY` | State | Aerodynamic force at each airframe station in body axes [N], shape (stations, 3). | Aerodynamic Load Distributions Body [N] |
| `CENTER_OF_PRESSURE_BODY` | StateArray | Small-angle center of pressure relative to dry CG [m]. | Center of Pressure Body [m] |
| `STATIC_MARGIN` | State | Distance from the center of pressure forward to the wet CG, in body diameters. Positive is stable. | Static Margin [cal] |

### Mass properties and layout

| Symbol | Type | Description | Track(s) |
|---|---|---|---|
| `WET_MASS` | State | Current vehicle mass [kg]. | Wet Mass [kg] |
| `FIRST_MOMENT_BODY` | StateArray | Mass first moment about dry CG [kg·m]. | — |
| `CG_DRY_BODY` | StateArray | Dry CG at the body origin [m]. | — |
| `CG_WET_BODY` | StateArray | Current wet CG relative to dry CG [m]. | Wet CG Body [m] |
| `INERTIA_ABOUT_DRY_CG` | State | 3×3 inertia tensor about dry CG [kg·m²]. | Inertia Tensor Dry CG [kg*m^2] |
| `INERTIA_ABOUT_WET_CG` | State | 3×3 inertia tensor about wet CG [kg·m²]. | Inertia Tensor Wet CG [kg*m^2] |
| `LIQUID_SETTLING_DIRECTION_BODY` | StateArray | Liquid settling direction in body coordinates. | Liquid Settling Direction Body |
| `OX_TANK_SURFACE_OFFSET` | State | Oxidizer liquid surface offset [m]. | — |
| `FUEL_TANK_SURFACE_OFFSET` | State | Fuel liquid surface offset [m]. | — |

### Fluids and controls

| Symbol | Type | Description | Track(s) |
|---|---|---|---|
| `COPV_PRESSURE` | State | Pressurant bottle pressure [Pa]. | COPV Pressure [psia] |
| `COPV_TEMPERATURE` | State | Pressurant bottle temperature [K]. | COPV Temperature [K] |
| `COPV_GAS_MASS` | State | Pressurant mass in bottle [kg]. | — |
| `COPV_GAS_DENSITY` | State | Pressurant density in bottle [kg/m³]. | — |
| `OX_BANG_BANG_STATE` | State | Oxidizer bang-bang pressurization command. | Ox Bang Bang State (expression) |
| `FUEL_BANG_BANG_STATE` | State | Fuel bang-bang pressurization command. | Fuel Bang Bang State (expression) |
| `OX_SWITCH_STATE` | State | Oxidizer high-flow switching state. | Ox Hi-Flow Switch State |
| `FUEL_SWITCH_STATE` | State | Fuel high-flow switching state. | Fuel Hi-Flow Switch State |
| `OX_PRESSURANT_FLOW` | State | Oxidizer total pressurant mass flow [kg/s]. | Ox Pressurant Flow [kg/s] |
| `FUEL_PRESSURANT_FLOW` | State | Fuel total pressurant mass flow [kg/s]. | Fuel Pressurant Flow [kg/s] |
| `OX_ULLAGE_PRESSURE` | State | Oxidizer ullage gas pressure [Pa]. | Ox Tank Pressure [psia] |
| `FUEL_ULLAGE_PRESSURE` | State | Fuel ullage gas pressure [Pa]. | Fuel Tank Pressure [psia] |
| `OX_ULLAGE_TEMPERATURE` | State | Oxidizer ullage gas temperature [K]. | Ox Ullage Temperature [K] |
| `FUEL_ULLAGE_TEMPERATURE` | State | Fuel ullage gas temperature [K]. | Fuel Ullage Temperature [K] |
| `OX_TANK_LIQUID_PRESSURE` | State | Oxidizer tank liquid pressure [Pa]. | — |
| `FUEL_TANK_LIQUID_PRESSURE` | State | Fuel tank liquid pressure [Pa]. | — |
| `OX_TANK_LIQUID_TEMPERATURE` | State | Oxidizer tank liquid temperature [K]. | — |
| `FUEL_TANK_LIQUID_TEMPERATURE` | State | Fuel tank liquid temperature [K]. | — |
| `OX_TANK_LIQUID_VOLUME` | State | Oxidizer tank liquid volume [m³]. | Ox Liquid Volume [L] |
| `FUEL_TANK_LIQUID_VOLUME` | State | Fuel tank liquid volume [m³]. | Fuel Liquid Volume [L] |
| `OX_TANK_ULLAGE_MASS` | State | Oxidizer ullage gas mass [kg]. | — |
| `OX_TANK_ULLAGE_DENSITY` | State | Oxidizer ullage gas density [kg/m³]. | — |
| `FUEL_TANK_ULLAGE_MASS` | State | Fuel ullage gas mass [kg]. | — |
| `FUEL_TANK_ULLAGE_DENSITY` | State | Fuel ullage gas density [kg/m³]. | — |
| `OX_TANK_LIQUID_MASS` | State | Oxidizer liquid mass [kg]. | Ox Tank Mass [kg] |
| `OX_TANK_LIQUID_DENSITY` | State | Oxidizer liquid density [kg/m³]. | — |
| `FUEL_TANK_LIQUID_MASS` | State | Fuel liquid mass [kg]. | Fuel Tank Mass [kg] |
| `FUEL_TANK_LIQUID_DENSITY` | State | Fuel liquid density [kg/m³]. | — |
| `OX_RELIEF_STATE` | State | Oxidizer relief valve state. | Ox Relief State |
| `FUEL_RELIEF_STATE` | State | Fuel relief valve state. | Fuel Relief State |
| `OX_SYSTEM_MASS_FLOW` | State | Oxidizer feed-system mass flow [kg/s]. | — |
| `FUEL_SYSTEM_MASS_FLOW` | State | Fuel feed-system mass flow [kg/s]. | — |
| `FMV_STATE` | State | Fuel main valve command/state. | Fuel Bang Bang State (expression); FMV State |
| `OMV_STATE` | State | Oxidizer main valve command/state. | Ox Bang Bang State (expression); OMV State |
| `OX_INJECTOR_MANIFOLD_PRESSURE` | State | Oxidizer injector manifold pressure [Pa]. | Ox Manifold Pressure [psia] |
| `FUEL_INJECTOR_MANIFOLD_PRESSURE` | State | Fuel injector manifold pressure [Pa]. | Fuel Manifold Pressure [psia] |
| `CHAMBER_PRESSURE` | State | Chamber pressure [Pa]. | Chamber Pressure [psia] |
| `MIXTURE_RATIO` | State | Oxidizer-to-fuel mass flow ratio. | Mixture Ratio |
| `CHAMBER_TEMPERATURE` | State | Chamber gas temperature [K]. | Chamber Temperature [K] |
| `NOZZLE_MASS_FLOW` | State | Nozzle discharge mass flow [kg/s]. | Nozzle Mass Flow [kg/s] |
| `OX_INJECTOR_MASS_FLOW` | State | Oxidizer injector mass flow [kg/s]. | Ox Injector Mass Flow [kg/s] |
| `FUEL_INJECTOR_MASS_FLOW` | State | Fuel injector mass flow [kg/s]. | Fuel Injector Mass Flow [kg/s] |
| `THRUST` | State | Thrust magnitude [N]. | Thrust [lbf] |
| `THRUST_COEFFICIENT` | State | Delivered thrust coefficient at ambient pressure, including `ETA_CF`. | Thrust Coefficient |
| `CHARACTERISTIC_VELOCITY` | State | Delivered characteristic velocity [m/s]: engine map value times `ETA_CSTAR`. | Characteristic Velocity [m/s] |
| `SPECIFIC_IMPULSE` | State | Delivered specific impulse [s]: thrust over nozzle mass flow and standard gravity. | Specific Impulse [s] |
| `TOTAL_IMPULSE` | State | Delivered total impulse [N·s]: thrust integrated over time. | Total Impulse [lbf*s] |
| `OX_ULLAGE_VOLUME` | Expression | Oxidizer ullage volume, container capacity minus liquid volume [m³]. | — |
| `FUEL_ULLAGE_VOLUME` | Expression | Fuel ullage volume, container capacity minus liquid volume [m³]. | — |
| `COMBUSTION_STATE` | Expression | Product of main valve states; combustion enable expression. | Shutdown Sequence |

### Other Vehicle objects

| Symbol | Type | Description |
|---|---|---|
| `Vehicle` | Network | FullFlow simulation network. |
| `LAYOUT_MAP`, `AERODYNAMICS_MAP`, `ENGINE_MAP`, `TERRAIN_MAP` | FullPlot file handles | Read persistent geometry, aerodynamic, engine and terrain data. |
| `COPV_VOLUME`, `OX_TANK_VOLUME`, `FUEL_TANK_VOLUME` | float | Container capacities read from the layout map [m³]. |
| `BODY_AXIS` | array (3,) | Body-frame unit vector toward the nose, read from the layout map. |
| `X,Y,Z`, `VX,VY,VZ`, `Q0…Q3`, etc. | State aliases | Individual elements of their parent StateArray, not separate states. |

## Components and functions

| File | Symbol | Role |
|---|---|---|
| Environment/Earth.py | Earth, Terrain | Convert launch position to ECEF/geodetic states and evaluate ground elevation from the terrain map. |
| Environment/Earth.py | AltitudeRate | Projects launch-frame velocity onto the local WGS84 up direction. |
| Environment/Earth.py | geodetic_to_ecef, ecef_to_geodetic | Forward/inverse WGS84 coordinate transformations. |
| Environment/Earth.py | enu_to_ecef_matrix, launch_to_ecef | Launch-frame rotation and translated position transform. |
| Environment/Earth.py | ecef_to_eci_matrix, ROTATION_ECEF_TO_ECI | Rotation from ECEF to ECI at the current time; not tracked. |
| Environment/Earth.py | PAD_HEIGHT, PAD_POSITION_ECEF, ROTATION_LAUNCH_TO_ECEF | Constant launch geometry, using the interpolated terrain height at the configured launch location; not states or independently tracked. |
| Environment/Earth.py | EARTH_RATE | Physical Earth rotation rate [rad/s], constant float used for gravity; not tracked. |
| Environment/Earth.py | EARTH_RATE_ECEF | Earth rotation vector in ECEF [rad/s], constant array; zero when `CONFIG.EARTH_ROTATION` is False; not tracked. |
| Vehicle.py | EARTH_RATE_LAUNCH | Shared constant StateArray [rad/s], set by Earth.py before Dynamics is loaded. Zero when `CONFIG.EARTH_ROTATION` is False; not tracked. |
| Environment/Gravity.py | Gravity | Evaluates effective gravity vector using J2 and centrifugal acceleration. |
| Environment/Atmosphere.py | Atmosphere | Interpolates pressure, temperature, density and speed of sound at altitude, latitude and longitude. |
| Dynamics/Frames.py | quaternion_to_rotation_matrix, quaternion_from_rail | Attitude rotation and the initial quaternion that points the layout's body axis up the rail. |
| Dynamics/Coriolis.py | Coriolis / VehicleCoriolis | Evaluates Coriolis force and moment about dry CG from Earth rotation, relative momentum and rigid-body motion. Outputs `force` and `moment` are local StateArrays, not tracked. |
| Dynamics/Kinetics.py | Velocity / VehicleVelocity | Converts momentum and mass properties into velocity and angular velocity. |
| Dynamics/Kinetics.py | Kinetics / VehicleMomentum | Calculates momentum rates from the applied loads; provides momentum dynamics. |
| Dynamics/Kinematics.py | Orientation / VehicleOrientation | Calculates the body-to-launch rotation matrix from the quaternion. |
| Dynamics/Kinematics.py | Kinematics / VehicleKinematics | Provides position and quaternion dynamics from velocities. |
| Dynamics/Motion.py | WEIGHT_BODY, THRUST_BODY, APPLIED_FORCE_BODY, APPLIED_MOMENT_BODY | Derived force and moment expressions, including Coriolis; support gating is applied to the net loads. |
| Aerodynamics/Freestream.py | Freestream | Computes flow angles and Mach number from body-relative airflow and speed of sound. |
| Aerodynamics/Freestream.py | StationAirflow / AirframeAirflow | Finds the airflow across the body and the angle of attack at each station, including the effect of body rotation. |
| Aerodynamics/Aerodynamics.py | MachTable / NormalSlope, AxialCoefficient | Interpolates each station's coefficient at the current Mach number. |
| Aerodynamics/NormalForce.py | NormalForce / AirframeNormalForce | Computes the sideways force at each station. |
| Aerodynamics/AxialForce.py | AxialForce / AirframeAxialForce | Computes the drag at each station. |
| Aerodynamics/Aerodynamics.py | STATIONS_BODY | Constant position of each airframe station relative to dry CG [m], shape (stations, 3). |
| Aerodynamics/Aerodynamics.py | Airstream quantities | Connects airspeed, dynamic pressure, flow angles, Mach number and static margin. |
| Layout/FluidDistribution.py | FluidDistribution, load_geometry, prepare_direction | Loads tank cells, prepares settling-direction geometry and computes liquid distribution. |
| Layout/Layout.py | COPVFluidDistribution, OxFluidDistribution, FuelFluidDistribution, VehicleInertia | Instantiates container distributions and aggregate mass properties. |
| Layout/Inertia.py | Inertia | Combines dry and fluid mass properties to obtain wet mass, first moment, CG and inertia. |
| Fluids/HeadPressure.py | HeadPressure | Computes hydrostatic pressure difference from settling direction, acceleration and liquid surface. |
| Fluids/Pressurization.py | COPVGas, COPV, OxLo, OxHi, FuelLo, FuelHi | Pressurant properties, storage and low/high-flow orifice components. |
| Fluids/Tanks.py | OxUllageGas, FuelUllageGas, TankOx, TankFuel | Gas and liquid property maps. |
| Fluids/Tanks.py | OxUllage, FuelUllage, OxTankLiquid, FuelTankLiquid | Gas and liquid volume components. |
| Fluids/Tanks.py | OxUllageBalance, FuelUllageBalance, OxRelief, FuelRelief, OxSystem, FuelSystem | Tank balances, relief and feed components. |
| Fluids/Tanks.py | PressureRelief | Relief threshold function. |
| Fluids/Engine.py | ManifoldOx, ManifoldFuel, EngineProperties | Interpolated injector fluid properties, and chamber gas properties with ideal nozzle performance. |
| Fluids/Engine.py | OxInjector, FuelInjector, OxManifold, FuelManifold, Chamber, Nozzle | Injector, balance and nozzle components. |
| Fluids/Engine.py | TotalImpulse / EngineImpulse | Integrates thrust over time. |
| Controls/BangBang.py | BangBang, OxBangBang, FuelBangBang | Pressure-based bang-bang command and sequences. |
| Controls/SwitchValves.py | SwitchValves, OxSwitchCondition, FuelSwitchCondition | Pressure-dependent switching functions and sequences. |
| Sequences/MainValves.py | LowPropellant, LowPropellantEvent, MainValveSequence | Propellant reserve detection and main valve/support sequencing. |
| Sequences/MainValves.py | OxLiquidSensor, FuelLiquidSensor | Liquid volume monitoring. |
| Sequences/MainValves.py | LOW_PROPELLANT_TRIGGERED | State used to retain a detected reserve crossing. |
| Sequences/Apogee.py | DetectApogee, ApogeeSequence, ApogeeSensor | Arm on ascent, localize the first zero altitude-rate crossing on descent, and stop the transient. |
| Sequences/Apogee.py | APOGEE_STATE | 0 waiting for ascent, 1 ascent confirmed, 2 apogee reached. |
| Flight.py | Solver, initialize, fly | Transient solver, initialization and flight execution. |

## Configuration and maps

| File | Responsibility |
|---|---|
| CONFIGURATION/ENVIRONMENT.py | Launch location, date/time and rail geometry. |
| CONFIGURATION/DYNAMICS.py | Earth rotation switch, initial position, momenta, nozzle direction, settling direction and support. |
| CONFIGURATION/AERODYNAMICS.py | Surface finish and drag multiplier. |
| CONFIGURATION/FLUIDS.py | Fluid identities, initial thermodynamic conditions and fluid-system inputs. |
| CONFIGURATION/ENGINE.py | Injector, chamber and nozzle inputs, nozzle chemistry model (`NFZ`) and efficiencies. |
| CONFIGURATION/CONTROLS.py | Control settings. |
| CONFIGURATION/SIMULATION.py | Time integration and output settings. |
| CONFIGURATION/MAPS.py | Map paths and group names. |
| Generators/Generate.py | Boolean selection and ordered generation of maps. |
| Generators/LayoutMapGenerator.py | Vehicle-specific layout and container geometry map; shared output schema. |
| Generators/AerodynamicsMapGenerator.py | Airframe load distribution for the current layout, from the layout map and the RASAero II deck. |
| Generators/FluidsMapGenerator.py | Pressurant, oxidizer and fuel property maps. |
| Generators/EngineMapGenerator.py | Chamber gas properties and ideal nozzle performance, indexed by chamber pressure, mixture ratio, expansion ratio and nfz. |
| Generators/TerrainMapGenerator.py | Regional ellipsoidal terrain grid. |
| Generators/AtmosphereMapGenerator.py | Fixed-time atmosphere property grid indexed by altitude, latitude and longitude. |
| Generators/MapData.py | Temporary HDF5 rectangular-grid writer used only by generators. |

Remaining aerodynamics work and the layout map format are described in [AERODYNAMICS_ROADMAP.md](AERODYNAMICS_ROADMAP.md). This glossary is a reference, not a replacement for the source; update it when symbols or track names change.
