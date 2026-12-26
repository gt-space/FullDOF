# Changes

## Units

Use any units that go together, such as kg, m, s and N, or slug, ft, s and lbf. spaceshot has none of its own. Angles are in radians.

Only the two files from the CAD have to know which ones:

```python
LayoutGenerator("VEHICLE.step", "LAYOUT.h5", length_unit="ft")
LAYOUT = Layout("Layout", VEHICLE, "LAYOUT.h5", "BOM.csv", mass_unit="slug")
```

They are m and kg otherwise. The CAD and the bill of materials can be in others, and are converted.

With masses in lb, a force has to be in lb ft/s^2 and not in lbf. Slugs and lbf go together, and so do slinches, inches and lbf.


## Layout

Make the map again, because old ones do not work.

Any part can now move during a flight. Set these on it, all zero to begin with:

| State | What it does |
|---|---|
| `rotation` | How far it has turned about the body x, y and z axes [rad] |
| `pivot` | The point it turns about, from the body origin |
| `displacement` | How far it has slid along x, y and z |

```python
CANARD_1 = LAYOUT["Intertank/Canard 1"]
CANARD_1.pivot.value = (-6.76, 0.20, 0.0)

Actuator("Canard 1 Actuator", VEHICLE, command=CANARD_1_COMMAND, position=CANARD_1.rotation[1], rate_limit=1.0)      # a component of your own
```

The mass, center of gravity and inertia of the vehicle follow. Give each part that moves by itself its own name in the CAD.

`center` is where a part was drawn, and `center_of_gravity` is where it is now. `material` is now a State.

Use `add` for a mass that the CAD leaves out. It replaces the unmodeled mass, and becomes a part like the others. It is a single point unless you give it an `inertia_per_mass`.

```python
WIRING = LAYOUT.add("Intertank/Wiring", mass=5.0, center=(-3.3, 0.02, 0.0))
```

`LAYOUT.parts` is a list of the path of every part.

spaceshot only uses the mass of a part, not its material. To get the mass from a material, set it from your side:

```python
WALL = LAYOUT["Fuel Tank/Wall"]
WALL.mass <<= ALUMINUM.density * WALL.volume
```

### Containers

A container is divided into about 200 elements, on a regular grid along the body axes and cut to its shape. Choose how many with `elements=`.

| | |
|---|---|
| `elements` | Center of each one, in the body frame |
| `element_volume` | Of each one |
| `element_inertia_per_mass` | Of each one, about its own center |

Fly with half and with twice as many. When the answer no longer changes, there are enough.


## Commodity

Anything that moves, drains, fills or burns inside of a body. You say how much is in each element, and it works out what that does to the body.

```python
TANK = LAYOUT["Fuel Tank/Volume"]

MOTION = FuelMotion("Fuel Motion", VEHICLE, tank=TANK, ...)       # a component of your own

FUEL = Commodity("Fuel", VEHICLE, motion=MOTION, container=TANK)
INERTIA = Inertia("Inertia", VEHICLE, masses=[LAYOUT, FUEL])
```

How it moves is up to you, in a component of your own. It has these States:

| | |
|---|---|
| `masses` | In each element |
| `velocities` | Of what is in each element, in body axes. Only for anything that swirls. Without them, what moves between elements is taken to move together as one. |
| `positions` | Of each mass. Only for something that is not in a container, such as a weight that slides. |
| `inertias_per_mass` | Of each mass about its own center. Can go with `positions`. |

A few things to know:

- It has to change smoothly. Fluid that jumps to a new place in an instant, or empties one element at a time, makes the solver fail or slow down.
- `masses` is one number for every element, so it can make a large file. Keep it out of the results with `ignored_export_attributes`.
- Without `accuracy=`, how fast it moves is only worked out roughly.


## Dynamics

### `Body`

Anything that moves because of the forces on it.

```python
ROCKET = Body("Rocket", VEHICLE, inertia=INERTIA, position=..., velocity=..., attitude=..., angular_velocity=...)
```

The position and velocity are of the body origin, in the launch frame. Those four are the start when you give them, and the motion after that. The acceleration is `ROCKET.velocity.derivative`.

The equations are in [DYNAMICS.md](DYNAMICS.md).

### `Force`

What pushes on a body, and where. The force and position are three numbers, or one row of three for each point.

```python
Force("Thrust", VEHICLE, body=ROCKET, force=StateArray([THRUST_FORCE, 0.0, 0.0]), position=(-9.6, 0.0, 0.0), mass_flow=ENGINE_FLOW)
```

`mass_flow` is mass that leaves there. Without it on an engine, the vehicle speeds up more than it should.

Nothing else acts on a body. Gravity and the effects of a turning planet are forces too, from your side.

### `Stage`

One body becoming others, several becoming one, or one with a new layout.

```python
Stage("Second Stage", VEHICLE, previous=STACK, bodies=[BOOSTER, UPPER_STAGE], start=SEPARATED)
Stage("Docking", VEHICLE, previous=[CHASER, TARGET], bodies=[JOINED], start=DOCKED)
```

When `start` becomes 1, `previous` stops and the `bodies` fly on from where it was. Until then they move along with it.

Bodies that join keep their total momentum and angular momentum, and line up with the first one. Give each one the origin and axes of the joined layout, so that they are all at the same position and attitude when they fit together.

### Accuracy

Fly with `accuracy=`, such as `solve(dt=0.02, t_final=60.0, accuracy=1e-5)`. Without it, the error only halves when `dt` does.


---

# spaceshot and Elytra Implementation Plan

**spaceshot** groups are physics that applies to any vehicle. **Elytra** groups are the things that make it Elytra.

The two are developed side by side. Each stage adds one kind of physics, and is checked on a solid rocket (against [RocketPy](https://github.com/RocketPy-Team/RocketPy)) and on Elytra before the next one starts.


## spaceshot Groups

| Group | What it adds | Comes from (old code) |
|---|---|---|
| **Layout** | Mass, CG and inertia of the parts | `Layout`, `Inertia` |
| **Dynamics** | Position, velocity, attitude, acceleration | `Dynamics` |
| **Forces** | Thrust and other forces at a point | Part of `Motion` |
| **Commodity** | What a fluid, solid or gas inside does to the body | `FluidDistribution` |
| **Aerodynamics** | Airspeed, angle of attack, aero forces | `Aerodynamics` |
| **Sequences** | Apogee, touchdown, stopping a run | `Sequences/Apogee` |
| **Structures** | Bending, margins, vibration | New, later |

Not in spaceshot:

- **Controls**, because control laws belong to a vehicle.
- **Generators**, because spaceshot only reads finished tables.
- **Environment**, such as gravity, Coriolis, atmosphere, wind and terrain, because it belongs to one place. It comes in as forces.
- **How a commodity moves**, such as settling, slosh, burning and head pressure, because there are too many ways. It comes in as the mass in each element.
- **Materials**, because spaceshot only needs what comes from them, such as the mass of a part.
- **Monte Carlo**, because FullFlow can already reset, run and save many cases.


## Elytra Groups

### Independent of spaceshot

These use only FullFlow or plain Python.

| Group | Contains |
|---|---|
| **CONFIGURATION** | All of Elytra's numbers |
| **Fluids** | Pressurization, tanks, engine |
| **Controls** | Bang-bang and valve logic |
| **Sequences** | Main valve timing |
| **Generators, Resources, Maps** | Scripts and tables from outside tools |

### Inputs to spaceshot

These describe Elytra using spaceshot's classes.

| Group | Contains |
|---|---|
| **Layout** | The CAD file, masses and materials |
| **Commodities** | Which fluid sits in which container, how it moves, and head pressure |
| **Aerodynamics** | Elytra's aero table and reference sizes |
| **Environment** | Gravity, Coriolis, launch site, atmosphere, wind, terrain and rail |
| **Flight, Dispersion** | What to run, and what to perturb |

`Commodities` is the only place Elytra's fluids and spaceshot meet. With fixed acceleration and ambient pressure, `Fluids` should run without spaceshot, like a test on a stand. That lets fluids be debugged separately from flight.


## Stages

Finish both checks before starting the next stage. If a result then goes wrong, the new physics is the cause.

| Done | Stage | New physics | spaceshot group | Solid rocket check | Elytra check |
|---|---|---|---|---|---|
| [ ] | **0** | None | None | - | Same flight |
| [ ] | **1** | Fixed mass | Layout | Hand calculation | Same dry mass, CG, inertia |
| [ ] | **2** | Motion | Dynamics, Forces | Free fall, free spin, constant thrust | Compare with old motion |
| [ ] | **3** | Changing mass | Commodity | Rocket equation, then RocketPy with no air | Same wet mass, CG, inertia |
| [ ] | **4** | Earth and air | None | RocketPy's atmosphere and gravity | Same ambient conditions |
| [ ] | **5** | Aero | Aerodynamics | RocketPy with drag, then stability | Same forces |
| [ ] | **6** | Flight affecting fluids | None | Not needed | Small, explainable change |
| [ ] | **7** | Launch and wind | Sequences | RocketPy with a rail and wind | Clear change |
| [ ] | **8** | Uncertainty | None | Any run replays exactly | Same nominal flight |
| [ ] | **Later** | Slosh, structures, parachute | Structures | - | - |

---

## Before the First Release

- [ ] Release FullFlow 6.0.0 to PyPI. spaceshot needs it, so `pip install spaceshot` cannot work before that.
- [ ] Add spaceshot as a trusted publisher on PyPI: owner `gt-space`, repository `spaceshot`, workflow `release.yml`.
- [ ] Read a STEP file and a bill of materials that came out of a real CAD program.
- [ ] Merge `package` into `main`.
- [ ] Publish a release on GitHub. `release.yml` then sends it to PyPI.
