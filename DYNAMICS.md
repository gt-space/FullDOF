# Dynamics

Dynamics takes the mass properties of a vehicle and the forces and moments on it, and works out how it moves in six degrees of freedom. It does not know what the forces are or where they come from.


## Who Does What

| Component | What it does |
|---|---|
| `Body` | Something that flies. Integrates its momentum, position and attitude |
| `Coriolis` | What the vehicle feels because the Earth turns |

The mass, first moment and inertia come from an `Inertia`, in `Layout`. The forces, moments and ports are lists:

```python
BODY = Body(
    "Body",
    VEHICLE,
    inertia=INERTIA,
    forces=[(THRUST_BODY, NOZZLE_POSITION), (WEIGHT_BODY, INERTIA.center_of_gravity)],
    moments=[ROLL_CONTROL_MOMENT],
    ports=[(NOZZLE_MASS_FLOW, NOZZLE_POSITION)],
    position=POSITION,
    quaternion=QUATERNION,
)
```

Positions on the vehicle are in the body frame, from its origin. `Body` works out how far each one is from the reference point.

`Body` makes a second component for the position and attitude, called `Kinematics`. The air pressure depends on where the vehicle is, and the engine depends on the air pressure. In one component, that would be a loop to solve at every step.


## Frames

| Frame | Used for |
|---|---|
| **Body** | Fixed to the vehicle. Everything is in it, except for the two below. |
| **Launch** | Position, and the velocity that changes it |

The equations treat the launch frame as one that does not accelerate or turn. `Coriolis` and `Gravity` have what comes from the Earth turning.


## The Reference Point

The dynamics are about one point that stays where it is on the vehicle. The position and velocity are of that point, and moments are about it. Use the dry center of gravity, or any point near the center of gravity.

It does not have to be the origin of the body frame. A layout is often measured from the nose tip, but do not use that as the reference point. The angular momentum about it is nearly all from the vehicle flying along, and small errors in that become large ones in how it turns.


## Symbols

| Symbol | Meaning |
|---|---|
| $m$ | Mass |
| $h$ | First moment: mass times how far the center of gravity is from the reference point |
| $I$ | Inertia about the reference point |
| $v,\ \omega$ | Velocity of the reference point, and angular velocity |
| $F,\ M$ | Total force, and total moment about the reference point |
| $\dot m_i,\ r_i,\ u_i$ | Mass flow out of a port, where the port is from the reference point, and its own velocity along the vehicle |
| $J,\ K$ | Momentum and angular momentum of what moves inside the vehicle or on its way out |
| $P,\ H$ | Momentum and angular momentum |


## Momentum

$$P = m\,v + \omega \times h + J$$

$$H = I\,\omega + h \times v + K$$

The momentum is integrated, not the velocity. Forces change momentum directly, so nothing has to be known about how fast the mass, center of gravity or inertia are changing. `Body` then solves these for $v$ and $\omega$, with the mass there is now.


## What Moves Inside

$$J = \frac{dh}{dt} + \sum_i \dot m_i\, r_i$$

The first term is how fast the first moment is changing, and the second adds back what changed only because mass left. Together they are exactly the momentum of the moving mass, whatever path it takes.

$K$ is the angular momentum of the same mass. `Inertia` works it out from how the center of gravity of each mass moves, which covers liquid that drains, a grain that burns, slosh, and a part that slides. A mass that swirls or turns by itself gives its own.

So whatever is inside the vehicle only has to give a mass, center of gravity and inertia. Pushing back on the vehicle follows from that.


## How the Forces Change It

$$\dot P = F - \omega \times P - \sum_i \dot m_i\,(v + \omega \times r_i + u_i)$$

$$\dot H = M - \omega \times H - v \times P - \sum_i \dot m_i\; r_i \times (v + \omega \times r_i + u_i)$$

The parts with $\omega \times$ and $v \times$ are there because the body axes turn and move. The parts with $\dot m_i$ are the momentum that leaving mass had from moving along with the vehicle. How it is pushed out is part of $F$.


## Position and Attitude

The position changes with the velocity in launch axes. The attitude is a quaternion $q$ from body axes to launch axes, with the scalar first:

$$\dot q = \tfrac12\, q \otimes \omega$$

Its length is set to one before it is used.


## Starting

Give the position and quaternion a value to start from, and the velocity and angular velocity too if it is already moving. The momentums follow from the first two equations.

While `free` is 0, the body is held. It stays where it is, also when thrust builds up or liquid starts to flow. It flies from the moment that `free` becomes 1.


## Stages

Make a `Body` for each thing that flies, with an `Inertia` of what is on it. The same layout or liquid can be in more than one:

```python
STACK_INERTIA = Inertia("Stack Inertia", VEHICLE, masses=[BOOSTER_LAYOUT, UPPER_LAYOUT, PROPELLANT], reference_point=STACK_DRY_CG)
UPPER_INERTIA = Inertia("Upper Inertia", VEHICLE, masses=[UPPER_LAYOUT], reference_point=UPPER_DRY_CG)

STACK = Body("Stack", VEHICLE, inertia=STACK_INERTIA, forces=STACK_FORCES, ports=PORTS, free=RELEASED, position=POSITION, quaternion=QUATERNION)
UPPER = Body("Upper Stage", VEHICLE, inertia=UPPER_INERTIA, forces=UPPER_FORCES, free=SEPARATED, rides_on=STACK)
```

The upper stage moves along with the stack until `SEPARATED` becomes 1, and flies by itself from there. Draw all layouts in the same body frame. Change `free` with a `Sequence` that has `event=True`, so that a step ends where it changes.

The stack also keeps flying after the separation, as if nothing had happened. Its results only mean something before it.

Each body needs its own gravity, air and other forces, because each one is somewhere else.


## Solving

Solve with `accuracy=`, such as `solve(dt=0.1, t_final=200.0, accuracy=1e-5)`. With a fixed step, the error only halves when the step does.


## What It Assumes

- The vehicle is rigid, apart from what moves inside.
- Leaving mass leaves at the position of its port.
