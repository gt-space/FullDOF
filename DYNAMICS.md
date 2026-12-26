# Dynamics

Dynamics takes the mass properties of a vehicle and the total force and moment on it, and works out how it moves in six degrees of freedom. It does not know what the forces are or where they come from.


## Who Does What

| Component | What it does |
|---|---|
| `Orientation` | Matrix from body axes to launch axes, from the quaternion |
| `Velocity` | Velocity and angular velocity, from the momentum |
| `Kinetics` | Integrates the momentum, from the force and moment |
| `Kinematics` | Integrates the position and the quaternion |
| `Coriolis` | What the vehicle feels because the Earth turns |

The mass, first moment and inertia come from an `Inertia`, in `Layout`. The forces are added up in the vehicle, with an expression:

```python
FORCE <<= THRUST_BODY + WEIGHT_BODY + AERODYNAMIC_FORCE_BODY + CORIOLIS.force
```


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

The momentum is integrated, not the velocity. Forces change momentum directly, so nothing has to be known about how fast the mass, center of gravity or inertia are changing. `Velocity` then solves these for $v$ and $\omega$, with the mass there is now.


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

`Orientation` sets its length to one before it uses it.


## Starting

Give the position, quaternion and both momentums a value to start from. The momentums are zero for a vehicle that is still. For one that is already moving, work them out with the two equations under [Momentum](#momentum).


## Solving

Solve with `accuracy=`, such as `solve(dt=0.1, t_final=200.0, accuracy=1e-5)`. With a fixed step, the error only halves when the step does.


## What It Assumes

- The vehicle is rigid, apart from what moves inside.
- Leaving mass leaves at the position of its port.
