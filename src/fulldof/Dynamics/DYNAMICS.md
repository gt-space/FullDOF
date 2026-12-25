# Dynamics

Dynamics takes a mass and any loads on it, and works out how it moves in six degrees of freedom. It does not know what the loads are or where they come from.

- [Who does what](#who-does-what)
- [Frames](#frames)
- [Symbols](#symbols)
- [The idea](#the-idea)
- [Kinetics](#kinetics)
- [Kinematics](#kinematics)
- [How it is solved](#how-it-is-solved)
- [Holding a body, and changing stage](#holding-a-body-and-changing-stage)
- [Adding a load](#adding-a-load)
- [What it assumes](#what-it-assumes)


## Who Does What

| File | What it does |
|---|---|
| `Load.py` | One load: a force, where it acts, and any mass that leaves there |
| `Kinetics.py` | Momentum, and how the loads change it |
| `Kinematics.py` | Position and attitude, and how the motion changes them |
| `Body.py` | Puts the two together and gives them to the solver |
| `Stage.py` | Hands the motion of one or more bodies to others |
| `Frames.py` | Quaternions and rotations |

The mass, center of gravity and inertia come from `Layout`. Every force comes in as a `Load`, including gravity and the effects of a turning frame. If it is not in the list of loads, it does not act on the body.


## Frames

| Frame | Used for |
|---|---|
| **Body** | Fixed to the body. Loads, positions on the body, the center of gravity and the inertia are in it. |
| **Launch** | Where the motion is tracked: position, velocity, attitude and momentum |

The equations treat the launch frame as one that does not accelerate or turn. If it does, that has to come in as a load.

$R$ is the matrix that takes a vector from body axes to launch axes.


## Symbols

| Symbol | Meaning | Axes |
|---|---|---|
| $m$ | Mass | |
| $c$ | Center of gravity, from the body origin | Body |
| $I$ | Inertia about the center of gravity | Body |
| $v$ | Velocity of the body origin | Body |
| $\omega$ | Angular velocity | Body |
| $F_i,\ M_i$ | Force and extra moment of a load | Body |
| $r_i$ | Where a load acts, from the body origin | Body |
| $\dot m_i$ | Mass leaving at $r_i$, below zero for mass coming in | |
| $J,\ K$ | Momentum and angular momentum of mass that moves inside the body | Body |
| $P,\ H$ | Momentum, and angular momentum about the center of gravity | Launch |


## The Idea

The momentum is integrated, not the velocity. Loads change momentum directly, so nothing has to be known about how fast the mass, center of gravity or inertia are changing. The velocity is then whatever gives that momentum with the mass there is now.

Thirteen numbers are integrated:

| Numbers | What | Changed by |
|---|---|---|
| 3 | $P$ | Forces |
| 3 | $H$ | Moments |
| 3 | Position of the center of gravity | Velocity |
| 4 | Attitude quaternion | Angular velocity |

They are in launch axes. In body axes they would turn with the body even with no load on it, and the solver would slowly lose some of them.

The angular momentum is about the center of gravity. About the body origin it would be mostly from the body moving along, and small errors in that would show up in the rotation.


## Kinetics

### Momentum

$$P = R\,\big[\,m\,(v + \omega \times c) + J\,\big]$$

$$H = R\,\big[\,I\,\omega + K\,\big]$$

The first part of each is the body moving as one solid piece. $J$ and $K$ are what is left: mass that moves relative to the body.

### Mass that moves inside

Mass can move inside the body, and it can leave. Both are in

$$J = \frac{d(mc)}{dt} + \sum_i \dot m_i\, r_i$$

The first term is how fast mass times center of gravity is changing, and the second adds back what changed only because mass left. Together they are exactly the momentum of the moving mass, whatever path it takes.

$K$ is the angular momentum of the same mass. A moving part gives its own. For anything that does not give one, it is zero about the body origin.

The center of gravity moves along the body at

$$\dot c = \frac{1}{m}\left[\frac{d(mc)}{dt} + c \sum_i \dot m_i\right]$$

### How the loads change it

$$\dot P = R \sum_i \Big[\,F_i - \dot m_i\,(v + \omega \times r_i)\,\Big]$$

$$\dot H = R \sum_i \Big[\,M_i + (r_i - c) \times F_i - \dot m_i\,(r_i - c) \times \big(\omega \times (r_i - c) - \dot c\big)\,\Big]$$

The parts with $F_i$ and $M_i$ are the load itself. The parts with $\dot m_i$ are the momentum that leaving mass had from moving along with the body. How it is pushed out is part of $F_i$.

Without the $\dot m_i$ parts, the mass would drop while the momentum stayed the same, and the body would speed up with nothing pushing it.


## Kinematics

The center of gravity is at

$$x_c = x + R\,c, \qquad \dot x_c = R\,(v + \omega \times c + \dot c)$$

where $x$ is the position of the body origin.

The attitude is a quaternion $q$ from body axes to launch axes, with the scalar first:

$$\dot q = \tfrac12\, q \otimes \omega + (1 - q \cdot q)\,q$$

The last term keeps its length at one. It is zero when the length is right, and $R$ always uses the quaternion with its length set to one.


## How It Is Solved

`Body` gives FullFlow three things for each of the thirteen numbers:

| Solved for | Integrated | Rate |
|---|---|---|
| `velocity` | $P$ | $\dot P$ |
| `angular_velocity` | $H$ | $\dot H$ |
| `position` | $x_c$ | $\dot x_c$ |
| `attitude` | $q$ | $\dot q$ |

FullFlow finds the velocity, angular velocity, position and attitude whose momentum is right at the end of the step. This is why the equations above never have to be turned around, and it is solved together with everything else in the model.

In the code:

1. `evaluate_states` works out where the body is (`evaluate_kinematics`), and its thirteen numbers from the motion (`momentum_from`, `placement`).
2. The loads are worked out. They can use the motion of the body.
3. `dynamics` works out the rates (`momentum_rate`, `placement_rate`) and gives everything to FullFlow.

The rates are in `dynamics` and not in `evaluate_states`, so that a load can depend on the motion without the two waiting for each other.

The acceleration of the body origin is `velocity.derivative`. It includes mass that speeds up or slows down inside the body, because that is part of $J$.

Solve with `accuracy=`. FullFlow then picks its own steps. With a fixed step, the error only halves when the step does, and swinging motion dies out faster than it should.


## Holding a Body, and Changing Stage

When `free` is 0, the loads do not move the body. They are replaced by whatever gives it the thirteen numbers it has to have:

$$\frac{(\text{numbers it has to have}) - (\text{numbers it had})}{\Delta t}$$

| Body | Numbers it has to have |
|---|---|
| Held by itself | The motion it had, so it stays still |
| Waiting for its `Stage` | The motion of the previous body, or of several locked together, with its own mass |
| Stopped by a `Stage` | The motion it had |

When a stage starts, each of its bodies already has the right momentum for its own mass, so nothing jumps.

When several bodies lock together, they line up with the attitude of the first one. With their total momentum $P$, and their total angular momentum $H$ about the center of gravity of all of them, the motion is

$$v_\text{cg} = \frac{P}{m} \qquad \omega = I^{-1} R^T H$$

where $m$ and $I$ are for all of them, placed as they are in their layouts. $J$ and $K$ are left out of $P$ and $H$ here, because each new body has its own.

`Stage` sets `free`, `staged` and `stopped`.


## Adding a Load

A load gives a force in body axes. If it is known in launch axes, turn it with the transpose of `body_to_launch`. This is a constant force on every kilogram, which acts at the center of gravity:

```python
class Weight(Component):
    def __init__(
        self,
        name: str,
        network: Network,
        body: Component,
        gravity: StateArray[3],
        force: StateArray[3],
    ):
        self.setup()

    def evaluate_states(self):
        R = self.body.body_to_launch.value
        self.force.value = self.body.inertia.mass.value * R.T @ self.gravity.value


FORCE = StateArray([0.0, 0.0, 0.0])

WEIGHT = Load("Weight", NETWORK, force=FORCE, position=INERTIA.center_of_gravity)
BODY = Body("Body", NETWORK, inertia=INERTIA, loads=[WEIGHT])

Weight("Weight Force", NETWORK, body=BODY, gravity=(0.0, 0.0, -9.81), force=FORCE)
```

Dynamics needs no change for a new kind of load.


## What It Assumes

- The body is rigid, apart from parts that are moved on purpose and mass that flows.
- Leaving mass leaves at the position of its load.
- Mass that moves inside has no angular momentum about the body origin, unless it gives one.
- Bodies in a `Stage` have the same body origin and axes.
