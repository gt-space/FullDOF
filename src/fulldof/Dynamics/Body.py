import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)

from .Kinematics import evaluate_kinematics, placement, placement_rate
from .Kinetics import momentum_from, momentum_rate


class Body(Component):
    """One rigid object that moves because of its loads.

    inertia             an Inertia or a Layout
    loads               a list of Load

    Where it is and how it moves. What you give these is how the flight starts:

    position            of the nose tip, in the launch frame [m]
    velocity            of the nose tip, in the launch frame [m/s]
    attitude            quaternion from body axes to launch axes, scalar first. It points straight
                        up if you leave it out.
    angular_velocity    in body axes [rad/s]

    What it flies in. The launch frame is fixed to the ground, with z up:

    gravity             in the launch frame [m/s^2]. For an Earth that turns, include the
                        centrifugal part.
    earth_rate          how fast the launch frame turns, in the launch frame [rad/s]
    flying              0 holds it still, such as on the launch pad. A Stage sets this for its bodies.

    For loads and plots:

    velocity_body               in body axes [m/s]
    body_to_launch              matrix from body axes to launch axes
    center_of_gravity_position  in the launch frame [m]

    The acceleration of the nose tip is velocity.derivative."""

    def __init__(
        self,
        name: str,
        network: Network,
        inertia: Component,
        loads: list[Component],
        position: StateArray[3] = (0.0, 0.0, 0.0),
        velocity: StateArray[3] = (0.0, 0.0, 0.0),
        attitude: StateArray[4] = (0.5**0.5, 0.0, -(0.5**0.5), 0.0),
        angular_velocity: StateArray[3] = (0.0, 0.0, 0.0),
        gravity: StateArray[3] = (0.0, 0.0, -9.80665),
        earth_rate: StateArray[3] = (0.0, 0.0, 0.0),
        flying: State = 1.0,
        velocity_body: StateArray[3] = None,
        body_to_launch: StateArray[3, 3] = None,
        center_of_gravity_position: StateArray[3] = None,
        stopped: State = 0.0,
        momentum: StateArray[13] = None,
        held_momentum: State = None,
    ):
        self.setup()

    @property
    def ignored_export_attributes(self):
        return {"stopped", "momentum", "held_momentum"}


    def evaluate_states(self):

        evaluate_kinematics(self)

        self.momentum.value = self.integrated(
            self.position.value,
            self.velocity.value,
            self.attitude.value,
            self.angular_velocity.value,
        )


    def integrated(self, position, velocity, attitude, omega):
        """Everything that is integrated: momentum, angular momentum, position and attitude."""

        return np.concatenate((
            momentum_from(self, velocity, attitude, omega),
            placement(self, position, attitude),
        ))


    def held_rate(self):
        """What keeps the body still, or moving along with another one, until it flies."""

        if self.held_momentum.is_assigned and self.stopped.value < 0.5:
            held = self.held_momentum.value
        else:
            held = self.integrated(
                self.position.previous,
                self.velocity.previous,
                self.attitude.previous,
                self.angular_velocity.previous,
            )

        dt = self.network.time.value - self.network.time.previous

        return (held - self.momentum.previous) / dt if dt > 0.0 else np.zeros(13)


    @property
    def dynamics(self):

        if self.flying.value >= 0.5 and self.stopped.value < 0.5:
            rate = np.concatenate((momentum_rate(self), placement_rate(self)))
        else:
            rate = self.held_rate()

        return (
            [(self.velocity[i], self.momentum[i], rate[i]) for i in range(3)]
            + [(self.angular_velocity[i], self.momentum[i + 3], rate[i + 3]) for i in range(3)]
            + [(self.position[i], self.momentum[i + 6], rate[i + 6]) for i in range(3)]
            + [(self.attitude[i], self.momentum[i + 9], rate[i + 9]) for i in range(4)]
        )
