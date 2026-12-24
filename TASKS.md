# FullDOF and Elytra Implementation Plan

**FullDOF** groups are physics that applies to any vehicle. **Elytra** groups are the things that make it Elytra.

The two are developed side by side. Each stage adds one kind of physics, and is checked on a solid rocket (against [RocketPy](https://github.com/RocketPy-Team/RocketPy)) and on Elytra before the next one starts.


## FullDOF Groups

| Group | What it adds | Comes from (old code) |
|---|---|---|
| **System** | No physics. `Vehicle`, and how things attach to it | `Vehicle.py` |
| **Layout** | Mass, CG and inertia of fixed parts; materials | `Layout`, `Inertia` |
| **Dynamics** | Position, velocity, attitude, acceleration | `Dynamics` |
| **Loads** | Thrust and other forces at a point | Part of `Motion` |
| **Commodities** | Fluids and solids that move, drain or burn; head pressure | `FluidDistribution`, `HeadPressure` |
| **Environment** | Earth, gravity, atmosphere, wind, terrain, launch rail | `Environment` |
| **Aerodynamics** | Airspeed, angle of attack, aero loads | `Aerodynamics` |
| **Sequences** | Apogee, touchdown, stopping a run | `Sequences/Apogee` |
| **MonteCarlo** | Perturbing, running and replaying | `MonteCarlo` |
| **Structures** | Bending, margins, vibration | New, later |

Not in FullDOF:

- **Controls**, because control laws belong to a vehicle.
- **Generators**, because FullDOF only reads finished tables.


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
| **Environment** | Launch site and rail settings |
| **Flight, Dispersion** | What to run |

`Commodities` is the only place Elytra's fluids and FullDOF meet. With fixed acceleration and ambient pressure, `Fluids` should run without FullDOF, like a test on a stand. That lets fluids be debugged separately from flight.


## Stages

Finish both checks before starting the next stage. If a result then goes wrong, the new physics is the cause.

| Done | Stage | New physics | FullDOF group | Solid rocket check | Elytra check |
|---|---|---|---|---|---|
| [ ] | **0** | None | System | - | Same flight |
| [ ] | **1** | Fixed mass | Layout | Hand calculation | Same dry mass, CG, inertia |
| [ ] | **2** | Motion | Dynamics, Loads | Free fall, free spin, constant thrust | Compare with old motion |
| [ ] | **3** | Changing mass | Commodities | Rocket equation, then RocketPy with no air | Same wet mass, CG, inertia |
| [ ] | **4** | Earth and air | Environment | RocketPy's atmosphere and gravity | Same ambient conditions |
| [ ] | **5** | Aero | Aerodynamics | RocketPy with drag, then stability | Same loads |
| [ ] | **6** | Flight affecting fluids | Commodities (head pressure) | Not needed | Small, explainable change |
| [ ] | **7** | Launch and wind | Environment, Sequences | RocketPy with a rail and wind | Clear change |
| [ ] | **8** | Uncertainty | MonteCarlo | Any run replays exactly | Same nominal flight |
| [ ] | **Later** | Slosh, structures, parachute | Commodities, Structures, Loads | - | - |

---

## Before the First Release

- [ ] Release FullFlow 5.0.2 to PyPI. FullDOF needs it, so `pip install fulldof` cannot work before that.
- [ ] Add FullDOF as a trusted publisher on PyPI: owner `gt-space`, repository `FullDOF`, workflow `release.yml`.
- [ ] Read a STEP file and a bill of materials that came out of a real CAD program.
- [ ] Merge `package` into `main`.
- [ ] Publish a release on GitHub. `release.yml` then sends it to PyPI.
