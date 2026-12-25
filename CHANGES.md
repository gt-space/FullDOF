# Changes

## Layout

The map no longer has slices. Old maps still work.

Any part can now move during a flight. Set these on it, all zero to begin with:

| State | What it does |
|---|---|
| `rotation` | How far it has turned about the body x, y and z axes [rad] |
| `pivot` | The point it turns about, from the body origin [m] |
| `displacement` | How far it has slid along x, y and z [m] |

```python
CANARD_1 = LAYOUT["Intertank/Canard 1"]
CANARD_1.pivot.value = (-6.76, 0.20, 0.0)

Actuator("Canard 1 Actuator", VEHICLE, command=CANARD_1_COMMAND, position=CANARD_1.rotation[1], rate_limit=1.0)
```

The mass, center of gravity and inertia of the vehicle follow. Give each part that moves by itself its own name in the CAD.

`center` is where a part was drawn, and `center_of_gravity` is where it is now. `material` is now a State.

Use `add` for a mass that the CAD leaves out. It replaces the unmodeled mass, and becomes a part like the others. It is a single point unless you give it an `inertia_per_mass`.

```python
WIRING = LAYOUT.add("Intertank/Wiring", mass=5.0, center=(-3.3, 0.02, 0.0))
```

`LAYOUT.parts` is a list of the path of every part.

FullDOF only uses the mass of a part, not its material. To get the mass from a material, set it from your side:

```python
WALL = LAYOUT["Fuel Tank/Wall"]
WALL.mass <<= ALUMINUM.density * WALL.volume
```


## Dynamics

### `Load`

A force, and where it acts. The force and position are three numbers, or one row of three for each point.

```python
THRUST = Load("Thrust", VEHICLE, force=StateArray([THRUST_FORCE, 0.0, 0.0]), position=(-9.6, 0.0, 0.0), mass_flow=ENGINE_FLOW)
```

`mass_flow` is mass that leaves there. Without it on an engine, the vehicle speeds up more than it should.

### `Body`

Anything that moves because of its loads.

```python
ROCKET = Body("Rocket", VEHICLE, inertia=INERTIA, loads=[THRUST, AERO], position=..., velocity=..., attitude=..., angular_velocity=...)
```

The position and velocity are of the body origin, in the launch frame. Those four are the start when you give them, and the motion after that. The acceleration is `ROCKET.velocity.derivative`.

Nothing acts on a body that is not in its loads. Gravity and the effects of a turning planet are loads too, and come from Environment.

The equations are in [DYNAMICS.md](DYNAMICS.md).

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


## Environment

None of these are needed. Without them, a body moves in empty space.

```python
PLANET = Planet(
    "Planet",
    NETWORK,
    latitude=...,                   # origin of the launch frame
    longitude=...,
    height=...,
    gravitational_parameter=...,
    radius=...,
    flattening=...,                 # these three are zero unless you give them
    J2=...,
    rotation_rate=...,
)

GRAVITY = Gravity("Gravity", NETWORK, planet=PLANET, body=BODY)
CORIOLIS = Coriolis("Coriolis", NETWORK, planet=PLANET, body=BODY)

BODY.loads.append(Load("Weight", NETWORK, GRAVITY.force, position=INERTIA.center_of_gravity))
BODY.loads.append(Load("Turning Planet", NETWORK, CORIOLIS.force, position=INERTIA.center_of_gravity, moment=CORIOLIS.moment))
```

`Coriolis` also has the centrifugal force. A rotation rate of zero turns both off. Gravity then leans a little from vertical if the planet is flattened, because down on a real planet includes the centrifugal force.


---

# FullDOF and Elytra Implementation Plan

**FullDOF** groups are physics that applies to any vehicle. **Elytra** groups are the things that make it Elytra.

The two are developed side by side. Each stage adds one kind of physics, and is checked on a solid rocket (against [RocketPy](https://github.com/RocketPy-Team/RocketPy)) and on Elytra before the next one starts.


## FullDOF Groups

| Group | What it adds | Comes from (old code) |
|---|---|---|
| **Layout** | Mass, CG and inertia of the parts | `Layout`, `Inertia` |
| **Dynamics** | Position, velocity, attitude, acceleration | `Dynamics` |
| **Loads** | Thrust and other forces at a point | Part of `Motion` |
| **Commodities** | Fluids and solids that move, drain or burn; head pressure | `FluidDistribution`, `HeadPressure` |
| **Environment** | Planet, gravity, Coriolis, altitude, launch rail | `Environment`, `Coriolis` |
| **Aerodynamics** | Airspeed, angle of attack, aero loads | `Aerodynamics` |
| **Sequences** | Apogee, touchdown, stopping a run | `Sequences/Apogee` |
| **Structures** | Bending, margins, vibration | New, later |

Not in FullDOF:

- **Controls**, because control laws belong to a vehicle.
- **Generators**, because FullDOF only reads finished tables.
- **Atmosphere, wind and terrain**, because they are tables for one place.
- **Materials**, because FullDOF only needs what comes from them, such as the mass of a part.
- **Monte Carlo**, because FullFlow can already reset, run and save many cases.


## Elytra Groups

### Independent of FullDOF

These use only FullFlow or plain Python.

| Group | Contains |
|---|---|
| **CONFIGURATION** | All of Elytra's numbers |
| **Fluids** | Pressurization, tanks, engine |
| **Controls** | Bang-bang and valve logic |
| **Sequences** | Main valve timing |
| **Generators, Resources, Maps** | Scripts and tables from outside tools |

### Inputs to FullDOF

These describe Elytra using FullDOF's classes.

| Group | Contains |
|---|---|
| **Layout** | The CAD file, masses and materials |
| **Commodities** | Which fluid sits in which container |
| **Aerodynamics** | Elytra's aero table and reference sizes |
| **Environment** | Earth's numbers, launch site, atmosphere, wind, terrain and rail settings |
| **Flight, Dispersion** | What to run, and what to perturb |

`Commodities` is the only place Elytra's fluids and FullDOF meet. With fixed acceleration and ambient pressure, `Fluids` should run without FullDOF, like a test on a stand. That lets fluids be debugged separately from flight.


## Stages

Finish both checks before starting the next stage. If a result then goes wrong, the new physics is the cause.

| Done | Stage | New physics | FullDOF group | Solid rocket check | Elytra check |
|---|---|---|---|---|---|
| [ ] | **0** | None | None | - | Same flight |
| [ ] | **1** | Fixed mass | Layout | Hand calculation | Same dry mass, CG, inertia |
| [ ] | **2** | Motion | Dynamics, Loads | Free fall, free spin, constant thrust | Compare with old motion |
| [ ] | **3** | Changing mass | Commodities | Rocket equation, then RocketPy with no air | Same wet mass, CG, inertia |
| [ ] | **4** | Earth and air | Environment | RocketPy's atmosphere and gravity | Same ambient conditions |
| [ ] | **5** | Aero | Aerodynamics | RocketPy with drag, then stability | Same loads |
| [ ] | **6** | Flight affecting fluids | Commodities (head pressure) | Not needed | Small, explainable change |
| [ ] | **7** | Launch and wind | Environment, Sequences | RocketPy with a rail and wind | Clear change |
| [ ] | **8** | Uncertainty | None | Any run replays exactly | Same nominal flight |
| [ ] | **Later** | Slosh, structures, parachute | Commodities, Structures, Loads | - | - |

---

## Before the First Release

- [ ] Release FullFlow 5.0.2 to PyPI. FullDOF needs it, so `pip install fulldof` cannot work before that.
- [ ] Add FullDOF as a trusted publisher on PyPI: owner `gt-space`, repository `FullDOF`, workflow `release.yml`.
- [ ] Read a STEP file and a bill of materials that came out of a real CAD program.
- [ ] Merge `package` into `main`.
- [ ] Publish a release on GitHub. `release.yml` then sends it to PyPI.
