# FullDOF Package Tasks

Splits this repo into **FullDOF**, a generic 6DOF package, and **Elytra**, the vehicle that uses it.

Only part 1 has to come first. After that, order is flexible as long as the "Needs" column is respected.


## Setup

FullDOF is built as a folder inside this repo, then copied into an empty `FullDOF` repo in `gt-space` and published to PyPI.

```text
gt-space/fulldof
├── fulldof/          the future package
└── everything else   Elytra
```

**Rule:** nothing inside `fulldof/` may import from outside it. That keeps the later move to a simple copy, and leaves Elytra's history behind.


## FullDOF Parts

| Done | # | Part | Needs | Done when |
|---|---|---|---|---|
| [ ] | 1 | **Foundation:** folder, `Vehicle` as a `Network`, `MassElement`, `Load`, saved Elytra reference | - | Elytra flies unchanged with `Vehicle` |
| [ ] | 2 | **Mass:** `Body`, totals for mass, CG and inertia | 1 | Matches hand calculations |
| [ ] | 3 | **Commodity:** liquid, gas, solid, and their rates | 2 | Rates match a finite-difference check |
| [ ] | 4 | **Motion:** velocity, momentum, attitude, analytic acceleration | 2 | A free spinning body keeps its momentum |
| [ ] | 5 | **Loads:** `Thrust`, `Force` | 1 | Constant thrust matches the rocket equation (with 4) |
| [ ] | 6 | **Head pressure** | 3, 4 | Matches `rho * a * h` in straight acceleration |
| [ ] | 7 | **Environment:** Earth, gravity, `Atmosphere`, `Terrain` | 1 | Matches current values |
| [ ] | 8 | **Wind** | 7 | Turns the rocket the right way |
| [ ] | 9 | **Aerodynamics:** `StationAerodynamics`, `CoefficientAerodynamics` | 4, 7 | Matches current loads |
| [ ] | 10 | **Rail, `Apogee`, `Touchdown`** | 4, 7 | No rotation until the rail ends |
| [ ] | 11 | **`Flight`** | 4, 7 | A whole flight in a few lines |
| [ ] | 12 | **`Parameter`, `MonteCarlo`** | 11 | Any run replays exactly |
| [ ] | 13 | **`Layout`, `Material`:** saved layouts, missing-property list | 2 | Elytra's mass properties match |
| [ ] | 14 | **STEP reader** | 13 | Matches SolidWorks' own mass properties |
| [ ] | 15 | **`Parachute`** | 5, 10 | Steady descent at the right speed |

Slosh and structures come later as new `MassElement` and `Load` classes, so they do not block anything.


## Moving Elytra Over

Swap in one piece at a time. The old and new parts share the same `Network`, so the results show whether a change is a bug. For "stay the same", compare at identical settings.

| Done | Swap | Uses parts | Elytra's results should |
|---|---|---|---|
| [ ] | **A.** Mass properties and fluids | 2, 3 | Stay the same |
| [ ] | **B.** Motion | 4, 5 | Change very slightly, from the new acceleration |
| [ ] | **C.** Head pressure | 6 | Change mainly after burnout |
| [ ] | **D.** Atmosphere, Earth, terrain | 7 | Stay the same |
| [ ] | **E.** Aerodynamics | 9 | Keep the same loads, with angle of attack now at the CG |
| [ ] | **F.** Rail and wind | 8, 10 | Change noticeably |
| [ ] | **G.** Parameters and dispersions | 11, 12 | Stay the same for a nominal flight |
| [ ] | **H.** Layout | 13, 14 | Stay the same until the CAD differs |
| [ ] | **I.** Delete the old modules | All above | Stay the same |

The body origin can stay at the dry CG until swap H, since the equations work about any fixed point on the body.


## FullFlow Items

| Done | Item | Blocks |
|---|---|---|
| [ ] | `Network` subclass works when compiled | Part 1, so check it first |
| [ ] | `stop=` in `solve()` | Nothing; `Apogee` can use `Sequence.abort` for now |
| [ ] | Starting values recomputed before each run | Varying loaded mass in part 12 |
| [ ] | Closed valves and a separate line area when `length` is set | Only adding flow inertia |
| [ ] | Smooth `Map` option, `Map` from CSV | Nothing |


## Possible Orders

| Goal | Order |
|---|---|
| **Safest path** (recommended) | 1, 2, 3, 5, 4, 6, 7, 9, 11, then the rest |
| **Publish soonest** | 1, 2, 5, 4, 7, 9, 11 |
| **Monte Carlo soonest** | "Publish soonest", then 12, 8, 10 |
| **CAD soonest** | 1, 2, 13, 14, then the safest path |

"Publish soonest" flies a simple solid rocket if the solid case from part 3 is added. Check it against RocketPy before releasing it as 0.0.1.


## Before Publishing

- [ ] FullFlow 5.0.2 is released
- [ ] License chosen (FullFlow is GPL-3.0-only)
- [ ] Agreement from the team and contributors
- [ ] Georgia Tech export control office has been asked
- [ ] No Elytra data, maps or CAD in the package
