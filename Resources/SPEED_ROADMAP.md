# Speed Roadmap

Goal: make a flight run faster without changing its results.

## How FullFlow spends its time

- **A state defined with `<<=` is not saved.** It is recalculated every time something reads it. The output of a component is calculated once and stored.
- **Components that depend on each other in a loop are repeated until they settle.** Everything else runs once per evaluation, in the right order.
- **Every state is copied as the solver steps,** including large arrays that never change.

So:

- Use `<<=` for simple math that is read once or twice.
- Use a component for anything expensive, or read in many places.
- Do not let one component both produce the velocity and use the forces. This also applies to roll and canards.

## Done

1. **Broke the false loop.** Sixteen components in aerodynamics, dynamics and the tanks were repeated about three times per evaluation, with no physical reason. `Velocity` now finds velocity from momentum, and `Kinetics` only finds the momentum rates. `Inertia` gets each liquid mass as density times volume instead of reading it from the tank `Volume`.
2. **Stored the rotation matrix.** `ROTATION_BODY_TO_LAUNCH` was rebuilt about 21 times per evaluation. It is now the output of `Orientation`.
3. **Replaced `np.cross` in `Kinetics` and `Coriolis`** with `cross` in `Dynamics/Frames.py`, which is faster for a single pair of vectors. `StationAirflow` keeps `np.cross`, because it works on all stations at once.

The 35 s flight went from 19 s to 7.5 s. Every track matched: to within 1e-9 in a calm flight and with `event=True` on the tank valves, and to within 1e-7 of its largest value in wind off a tilted rail.

## Dropped

**Keeping the aerodynamic tables out of states.** It saved nothing when it was timed again after the first three steps.

## What is left

Almost all of the remaining time is inside FullFlow, so more changes here would gain little.

## Checking a change

Fly before and after, once calm and once with wind and a tilted rail, and compare every track. Differences should stay near 1e-8 of each track's largest value. Update the component list in `GLOSSARY.md` as components are added or removed.
