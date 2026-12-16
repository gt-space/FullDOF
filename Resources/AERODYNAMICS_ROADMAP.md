# Aerodynamics Roadmap

Goal: provide vehicle-independent aerodynamic components using compact, vehicle-specific HDF5 maps and the existing body-frame dynamics interface.

## Decisions

- The layout map is the source of physical geometry. Vehicle-specific geometry belongs in the layout generator, not in runtime aerodynamic components. Surface finish and the drag multiplier are modeling choices and belong in `CONFIGURATION/AERODYNAMICS.py`.
- Flights read only `Maps/AERODYNAMICS_MAP.h5`. The source decks are used only by the map generator, and their Python scripts are not used at all. `dragmodel.h5` is too large for Git, so it is added to `Resources/` by hand when the map is regenerated.
- Aerodynamics, Dynamics, Environment and Controls communicate through `Vehicle.py`, without imports between subsystem folders. Kinetics and Kinematics remain unchanged.
- The airframe load is computed as a distribution along the body. Dynamics uses its sum, and structural analysis can use the distribution itself, so both come from one model.
- Use SI units in the map. The deck's inches stay inside the generator.

## Airframe map

`python -m Generators.AerodynamicsMapGenerator` evaluates the deck for the current layout.

| Group | Axes | Output |
| --- | --- | --- |
| `airframe` | `mach`, `station` | `normal_slope`: normal force slope per radian carried by each station. `axial`: zero-angle axial force coefficient carried by each station, engine off, with the base drag on the last station |
| `base` | `mach` | `power_on_credit`: base drag coefficient removed while the engine fires |
| `crossflow` | `crossflow_mach` | `coefficient`: viscous crossflow force coefficient over sin²α |
| `crossflow_shape` | `station` | `share`: fraction of the crossflow force carried by each station |
| `reference` | | Reference area and diameter, and the deck's largest angle of attack |
| `layout` | | Copies of the layout values used, for reference |

Stations are in metres aft of the nose tip, so a change in mass does not change the map.

At Mach number M and angle of attack α, each station carries

    normal = q A [normal_slope(M) α + share coefficient(M sin α) sin²α]
    axial  = q A axial(M) / cos²α

Do not tabulate normal force or center of pressure against angle of attack instead. The deck only has results at 0, 5, 10 and 15 degrees, and interpolating those gives a poor slope at small angles. Building the force from its parts agrees with RASAero II's own results at 4 degrees to a median of 0.07%, compared with 5% for interpolation.

### Assumptions and limits

- The totals are RASAero II's. How each part's load is spread along the body is an assumption of the deck. It does not affect rigid-body motion, apart from slightly affecting damping, but it does matter for bending loads.
- The deck covers Mach 0.1 to 10 and 0 to 15 degrees. Below Mach 0.1 the coefficients are held. Above Mach 10 the simulation stops. Beyond 15 degrees the simulation continues, because a windy launch starts there at almost no airspeed, but the loads are only rough. Check `TOTAL_ANGLE_OF_ATTACK` before trusting them.
- The deck covers four fins that end at the aft plane or at the start of the boattail, and a nozzle exit flush with the aft plane. Elytra's nozzle exit is 90 mm inside the boattail.
- Elytra's fin root chord (20 in) and tip chord (8 in) are at the deck's upper limits.
- The deck assumes sea-level air at every Mach number. Skin friction is about half of the drag, so drag reads low at high altitude.

## Done

1. Layout map with the required geometry.
2. Aerodynamics map and generator.
3. Airframe loads, connected to `Motion.py` through `Vehicle.py`.

## Next

4. Roll: fin cant moment and roll damping. The airframe currently has neither.
5. Canards: a load at each panel, driven by a `CANARD_DEFLECTION` state. The `roll/coefficient` table in `canardmodel.h5` is the normal force coefficient of one panel on that panel's own area. It does not vary with body angle of attack. The layout still needs the roll angle of each panel.
6. Wind. A 10 m/s crosswind at rail exit is about 16 degrees angle of attack, just outside the deck.

## Later

- Structural loads, from the tracked `AERODYNAMIC_LOAD_DISTRIBUTIONS_BODY` at `STATIONS_BODY` in `Aerodynamics.py`. These also need the dry mass distribution in the layout map.
- Skin friction correction for altitude.
- Canard control Sequence.
- Rail constraint and landing detection.
- Remaining environment verification (coordinate transformations, gravity and atmospheric interpolation).
