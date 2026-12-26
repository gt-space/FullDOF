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


## What Is Inside the Vehicle

Describe a liquid, a gas, a grain or slosh with a `Commodity`. It only has to know how much there is and where it is:

```python
FUEL = Commodity("Fuel", VEHICLE, mass=FUEL_MASS, center_of_gravity=FUEL_CENTER_OF_GRAVITY, inertia_per_mass=FUEL_INERTIA_PER_MASS)
SLOSH = Commodity("Fuel Slosh", VEHICLE, mass=SLOSH_MASS, center_of_gravity=REST_POSITION + SWING)
```

What makes it move is in the vehicle, as an expression or a component of your own. Without `inertia_per_mass`, it is a single point.

`Inertia` takes anything that has these States, and they can all change during a run:

| State | |
|---|---|
| `mass` | |
| `center_of_gravity` | In the body frame |
| `inertia` | About its center of gravity, in body axes |
| `internal_angular_momentum` | Only for something that swirls or turns by itself |

`Inertia` adds them up with the layout, and works out how what moves inside pushes on the vehicle:

```python
INERTIA = Inertia("Inertia", VEHICLE, masses=[LAYOUT, FUEL, OXIDIZER], reference_point=DRY_CENTER_OF_GRAVITY)
```

They have to change smoothly. Adding up the elements of a container once, and looking up how far the liquid reaches during the run, is much faster than going through all of them every time.


## Dynamics

A `Body` is something that flies: a whole vehicle, or one stage of it. It takes an `Inertia` and lists of forces, moments and ports. How to use it, how to separate stages, and the equations are in [DYNAMICS.md](DYNAMICS.md).

Everything is about the `reference_point` of the `Inertia`. Use the dry center of gravity, and not the nose tip.

Fly with `accuracy=`, such as `solve(dt=0.1, t_final=200.0, accuracy=1e-5)`. Without it, the error only halves when `dt` does.


---

# spaceshot and Elytra Implementation Plan

**spaceshot** groups are physics that applies to any vehicle. **Elytra** groups are the things that make it Elytra.

The two are developed side by side. Each stage adds one kind of physics, and is checked on a solid rocket (against [RocketPy](https://github.com/RocketPy-Team/RocketPy)) and on Elytra before the next one starts.


## spaceshot Groups

| Group | What it adds | Comes from (old code) |
|---|---|---|
| **Layout** | Mass, CG and inertia of the parts | `Layout`, `Inertia` |
| **Dynamics** | Position, velocity, attitude, acceleration | `Dynamics` |
| **Aerodynamics** | Airspeed, angle of attack, aero forces | `Aerodynamics` |
| **Sequences** | Apogee, touchdown, stopping a run | `Sequences/Apogee` |
| **Structures** | Bending, margins, vibration | New, later |

Not in spaceshot:

- **Controls**, because control laws belong to a vehicle.
- **Generators**, because spaceshot only reads finished tables.
- **Environment**, such as gravity, Coriolis, atmosphere, wind and terrain, because it belongs to one place. It comes in as forces.
- **What is inside the vehicle**, such as liquids, grains, slosh and head pressure, because there are too many ways. It comes in as a mass, center of gravity and inertia.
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
| [ ] | **2** | Motion | Dynamics | Free fall, free spin, constant thrust | Compare with old motion |
| [ ] | **3** | Changing mass | Layout, Dynamics | Rocket equation, then RocketPy with no air | Same wet mass, CG, inertia |
| [ ] | **4** | Earth and air | None | RocketPy's atmosphere and gravity | Same ambient conditions |
| [ ] | **5** | Aero | Aerodynamics | RocketPy with drag, then stability | Same forces |
| [ ] | **6** | Flight affecting fluids | None | Not needed | Small, explainable change |
| [ ] | **7** | Launch and wind | Sequences | RocketPy with a rail and wind | Clear change |
| [ ] | **8** | Uncertainty | None | Any run replays exactly | Same nominal flight |
| [ ] | **Later** | Staging, slosh, structures, parachute | Structures | - | - |

---

## Before the First Release

- [ ] Release FullFlow 6.0.0 to PyPI. spaceshot needs it, so `pip install spaceshot` cannot work before that.
- [ ] Add spaceshot as a trusted publisher on PyPI: owner `gt-space`, repository `spaceshot`, workflow `release.yml`.
- [ ] Read a STEP file and a bill of materials that came out of a real CAD program.
- [ ] Merge `package` into `main`.
- [ ] Publish a release on GitHub. `release.yml` then sends it to PyPI.
