# Aerodynamics Roadmap

Goal: vehicle-independent aerodynamic components that read small, vehicle-specific maps and give Dynamics a body-frame force and a moment about dry CG.

## Rules

- **Body frame:** right-handed, origin at dry CG, +X toward the nose. Rotation about X is roll, and angle of attack and sideslip are `atan2(vz, vx)` and `asin(vy / V)`. Every layout follows this, whatever it was made from. A CAD generator rotates the model into this frame when it reads it.
- **Layout map:** the only source of physical geometry. It holds what the vehicle has, and each consumer reads what it needs.
- **Flights only read maps.** `dragmodel.h5` and `canardmodel.h5` are used only by the aerodynamics map generator, and their Python scripts are not used. `dragmodel.h5` is too large for Git, so copy it into `Resources/` by hand to regenerate the map.
- **Modeling choices** such as surface finish and drag multiplier belong in `CONFIGURATION/AERODYNAMICS.py`.
- Subsystems share states through `Vehicle.py`, without importing each other. Kinetics and Kinematics do not change.
- SI units in every map.

## Done

1. Layout map with the outer dimensions, tank outlets, and mass properties from one mass model.
2. Aerodynamics map and its generator.
3. Airframe normal force and drag at 200 stations, summed into a force and a moment. Pitch and yaw damping come from each station seeing its own airflow.
4. Connection to `Motion.py`.

## Remaining steps

### 1. Roll from the fins

The airframe has no roll moment or roll damping yet.

- Generator: add the fin normal force slope against Mach number to the map. The generator already reads it from the deck (`fin_cna`). It is the slope of one pair of fins, so four fins in roll give twice that.
- Add both moments along `BODY_AXIS` to `AERODYNAMIC_MOMENT_BODY`:

      cant    =  2 slope cant_angle y q A
      damping = -2 slope (p / V) k² q A

  Here `p` is roll rate, `y` is the mean distance of the fin area from the body axis, and `k²` is the mean of that distance squared. Both come from the layout's fin dimensions. For Elytra, y = 0.275 m and k² = 0.0825 m².
- Check: the roll rate should settle toward `cant_angle V y / k²`.
- Watch for roll resonance. With the Sizer's 0.1 degree cant, an estimate puts the roll rate at 1.3 Hz by burnout. It passes the pitch frequency near 21 s, at about 1 Hz, where small asymmetries can build up into a large angle of attack.

### 2. Canards

- **Layout:** for each panel, the point where its force acts (`position_body`) and its span direction (`span_direction_body`), as 3D vectors. Also the shared root chord and span. Elytra has two opposite panels with a 0.25 m root chord and 0.0717 m span, acting 50 mm aft of the start of IT2. Still needed: which body axis they lie along.
- **Map:** one table of panel normal force coefficient against Mach number and incidence, from `roll/coefficient` in `canardmodel.h5`. It is based on one panel's area (0.00896 m²) and does not change with body angle of attack, so one slice is enough.
- **Loads:** one point load per panel. The panel normal is `BODY_AXIS x span_direction`. Its incidence is the local flow angle in that direction plus the deflection. Normals on opposite panels point opposite ways, so one shared deflection gives pure roll. Summing with `position x force`, as the airframe does, gives pitch, yaw and roll together.
- **Corrections from the Sizer config:** lift carried over by the body (1.49), roll lost to the canard wake on the fins (0.5), and the canard drag settings.
- **State:** `CANARD_DEFLECTION` in `Vehicle.py`, starting from `CONFIGURATION/CONTROLS.py`. A control Sequence can drive it later.
- The table stops at 10 degrees of incidence, which airflow and deflection share. Decide what happens beyond it.
- Check: at 10 degrees of deflection, expect about 120 N·m near peak dynamic pressure, against about 50 N·m from fin cant.

### 3. Launch rail

`RAIL_LENGTH` is not used, so the vehicle can tilt as soon as it is released. In a 5 m/s wind it has tilted 0.6 degrees after 15 m. Until it has moved `RAIL_LENGTH` along the rail, allow only motion along the rail, with no rotation. This replaces the temporary ground support.

### 4. Wind

- Read wind against altitude into `WIND_VELOCITY`. The airflow states already subtract it, so the load components do not change.
- A 10 m/s crosswind gives about 15 degrees angle of attack at rail exit, which is the deck's limit. Beyond it, the linear normal force is held and drag fades out. Decide whether that is good enough.

### 5. End of flight

Stop the simulation at the ground. It currently keeps integrating and stalls.

### 6. Validation

- Explain the static margin. The minimum is 1.66 calibers, and the Sizer config reports about 2.0. Canards should account for only part of the gap.
- Compare drag, normal force and center of pressure with a RASAero II run of Elytra itself.
- Correct skin friction for altitude. The deck assumes sea-level air at every Mach number, and friction is about half of the drag, so drag reads low at high altitude.
- Settle the nozzle position. The deck assumes the exit is flush with the aft plane, but the layout has it 90 mm inside the boattail.

## Aerodynamics map

`python -m Generators.AerodynamicsMapGenerator` evaluates the deck for the current layout. Regenerate it when the outer shape, nozzle exit area or surface finish changes. A change in mass does not need a new map, because stations are measured from the nose tip.

| Group | Axes | Output |
| --- | --- | --- |
| `airframe` | `mach`, `station` | `normal_slope`: normal force slope per radian at each station. `axial`: drag coefficient at each station at zero angle of attack, engine off, with the base drag on the last station |
| `base` | `mach` | `power_on_credit`: base drag coefficient removed while the engine fires |
| `crossflow` | `crossflow_mach` | `coefficient`: viscous crossflow force coefficient over sin²α |
| `crossflow_shape` | `station` | `share`: fraction of the crossflow force at each station |
| `reference` | | Reference area and diameter, and the deck's largest angle of attack |
| `layout` | | The layout values the map was made from, for reference |

At Mach number M and angle of attack α, each station carries

    normal = q A [normal_slope(M) α + share coefficient(M sin α) sin²α]
    axial  = q A axial(M) / cos²α

Do not tabulate normal force or center of pressure against angle of attack instead. The deck only has results at 0, 5, 10 and 15 degrees, and interpolating those gives a poor slope at small angles. Building the force from its parts agrees with RASAero II's own results at 4 degrees to a median of 0.07%, compared with 5% for interpolation.

### Limits

- The totals are RASAero II's. How each part's load is spread along the body is an assumption of the deck.
- The deck covers Mach 0.1 to 10 and 0 to 15 degrees. Below Mach 0.1 the coefficients are held. Above Mach 10 the simulation stops. Beyond 15 degrees it continues, but the loads are only rough.
- The deck covers four fins that end at the aft plane or at the start of the boattail. Elytra's fin root chord (20 in) and tip chord (8 in) are at its upper limits.

## Layout map

`python -m Generators.LayoutMapGenerator` writes `Maps/LAYOUT_MAP.h5`. A CAD generator will write the same datasets, so only the generator changes.

| Dataset | Shape | Meaning |
| --- | --- | --- |
| `vehicle/dry_mass` | scalar | Dry mass [kg] |
| `vehicle/dry_inertia` | (3, 3) | Dry inertia about dry CG [kg·m²] |
| `containers/<name>/total_volume` | scalar | Capacity, equal to the sum of the cell volumes [m³] |
| `containers/<name>/cell_volume` | (C,) | Cell volumes [m³] |
| `containers/<name>/cell_first_moment` | (C, 3) | Integral of position over each cell [m⁴] |
| `containers/<name>/cell_inertia` | (C, 3, 3) | Geometric inertia of each cell about the body origin [m⁵] |
| `ports/<name>/position_body` | (3,) | Port location [m] |
| `ports/<name>/direction_body` | (3,) | Outward unit vector |
| `ports/<name>/area` | scalar | Opening area, where it is needed [m²] |
| `geometry/vertices`, `geometry/faces` | (N, 3), (M, 3) | Outer surface mesh [m], with zero-based triangles counterclockwise from outside |
| `geometry/groups/<name>/face_indices` | (K,) | Faces that belong to a named part |
| `geometry/features/<part>/<field>` | varies | Named measurements, listed below |

Cells can have any shape, size and order. The simulation reads the `copv`, `oxidizer_tank` and `fuel_tank` containers, and the `nozzle_exit`, `oxidizer_tank_outlet` and `fuel_tank_outlet` ports.

Features are measured by the source, because measuring them from the mesh would also pick up details such as rail buttons. Stations are distances aft of the nose tip.

| Feature | Units | Meaning |
| --- | --- | --- |
| `airframe/length` | m | Nose tip to aft plane |
| `airframe/diameter` | m | Cylindrical body diameter, which sets the reference area |
| `airframe/nose_tip_position_body` | m | Nose tip, shape (3,) |
| `airframe/axis_body` | 1 | Unit vector toward the nose, always +X, shape (3,) |
| `nosecone/profile` | text | `von_karman`, `ogive` or `conical` |
| `nosecone/length` | m | Nose tip to shoulder |
| `boattail/length`, `boattail/aft_diameter` | m | Boattail dimensions |
| `fins/count` | 1 | Number of identical fins |
| `fins/root_chord`, `fins/tip_chord`, `fins/span`, `fins/thickness` | m | Fin dimensions, with the span of one exposed fin |
| `fins/tip_leading_edge_offset` | m | Distance from the root leading edge aft to the tip leading edge |
| `fins/root_leading_edge_station` | m | Root leading edge |
| `fins/cant_angle` | rad | Fin cant |

Elytra's layout comes from the Sizer config. Dry mass, dry CG and dry inertia come from the same axial mass cells, with each cell's mass in a thin ring at the local outer radius. The mesh has a sharp nose, uncanted fins, and open ends at the aft rim and fin roots.

Before CAD replaces the Sizer config, change `write_map` in the layout generator to take finished container cells. It currently takes ellipsoidal tank dimensions and builds the cells itself.
