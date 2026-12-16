# Speed Roadmap

Goal: make a flight run faster without changing its results.

All four steps were tested together in a scratch copy. A 35 s flight went from about 20 s to 9 s. Every track matched: to better than 1e-9 in a calm flight, and to about 8 digits in wind off a tilted rail.

## How FullFlow spends its time

- **A state defined with `<<=` is not saved.** It is recalculated every time something reads it. The output of a component is calculated once and stored.
- **Components that depend on each other in a loop are repeated until they settle.** Everything else runs once per evaluation, in the right order.
- **Every state is copied as the solver steps,** including large arrays that never change.

So:

- Use `<<=` for simple math that is read once or twice.
- Use a component for anything expensive, or read in many places.
- Do not let one component both produce the velocity and use the forces. This also applies to roll and canards.

## Steps

Savings are for each step on its own, so they overlap and do not add up exactly.

### 1. Break the false loop (about 12 s)

Sixteen components in aerodynamics, dynamics and the tanks are in one loop and run about three times per evaluation. Two things cause it, and neither is real physics. Both have to be fixed for the loop to go away.

- **`Kinetics` does two jobs.** It finds velocity from momentum, then finds the momentum rates from the forces. The aerodynamic forces need that velocity, so `Kinetics` appears to depend on itself. Split it in `Dynamics/Kinetics.py`:
  - `Velocity`: mass, first moment, inertia, momentum and ports in, `VELOCITY_BODY` and `ANGULAR_VELOCITY` out.
  - `Kinetics`: momentum, velocity, forces, moments and ports in, momentum rates out.
- **`Inertia` reads the tank liquid masses from the `Volume` components,** which also read the flow rates. Those depend on head pressure, and so on acceleration. The mass is only density times volume, so in `Layout/Layout.py` pass `OX_TANK_LIQUID_DENSITY * OX_TANK_LIQUID_VOLUME` instead of `OX_TANK_LIQUID_MASS`, and the same for fuel.

### 2. Store the rotation matrix (about 4.5 s)

`ROTATION_BODY_TO_LAUNCH` is a `<<=` function, so it is rebuilt about 21 times per evaluation, or 304,596 times in a flight. Make it the output of a small `Orientation` component in `Dynamics/Kinematics.py`, with `QUATERNION` as its input.

### 3. Replace `np.cross` in `Kinetics` and `Coriolis` (about 1.5 s)

`np.cross` is slow for a single pair of vectors. Add this to `Dynamics/Frames.py` and use it in both:

```python
def cross(a, b):
    """Cross product of two 3-vectors."""
    ax, ay, az = a
    bx, by, bz = b
    return np.array([ay*bz - az*by, az*bx - ax*bz, ax*by - ay*bx])
```

Keep `np.cross` in `StationAirflow`, which works on all stations at once.

### 4. Keep the aerodynamic tables out of states (about 1 s)

`MachTable` stores two 74 x 200 tables as states, so they are copied over and over. Replace the component with `NORMAL_SLOPE` and `AXIAL_COEFFICIENT` states, each defined with `<<=` from a function that holds its table and interpolates at `MACH_NUMBER`. Only one component reads each of them during a solve, so nothing is recalculated.

## Optional cleanup

These make little or no difference to speed.

- `Vehicle.py` has about 40 names that nothing uses, such as `VX`, `Q0` and `CG_WET_X`, plus `CG_DRY_BODY`.
- `VERBOSE = False` saves up to about a second per flight.

## Checking each step

Fly before and after each step, once calm and once with wind and a tilted rail, and compare every track. Differences should stay near 1e-8 of each track's largest value. Update the component list in `GLOSSARY.md` as components are added or removed.
