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
    """A rigid object with six degrees of freedom, moved by its loads.

    inertia             an Inertia or a Layout
    loads               a list of Load. Nothing acts on the body that is not in it.

    Where it is and how it moves. What you give these is the start:

    position            of the body origin, in the launch frame [m]
    velocity            of the body origin, in the launch frame [m/s]
    attitude            quaternion from body axes to launch axes, scalar first
    angular_velocity    in body axes [rad/s]

    Worked out from those:

    velocity_body               in body axes [m/s]
    body_to_launch              matrix from body axes to launch axes
    center_of_gravity_position  in the launch frame [m]

    The acceleration of the body origin is velocity.derivative."""

    def __init__(
        self,
        name: str,
        network: Network,
        inertia: Component,
        loads: list[Component],
        position: StateArray[3] = (0.0, 0.0, 0.0),
        velocity: StateArray[3] = (0.0, 0.0, 0.0),
        attitude: StateArray[4] = (1.0, 0.0, 0.0, 0.0),
        angular_velocity: StateArray[3] = (0.0, 0.0, 0.0),
        velocity_body: StateArray[3] = None,
        body_to_launch: StateArray[3, 3] = None,
        center_of_gravity_position: StateArray[3] = None,
        integrated: StateArray[13] = None,
        staged: State = None,
        waiting: State = 0.0,
        stopped: State = 0.0,
    ):
        self.setup()

    @property
    def ignored_export_attributes(self):
        return {"integrated", "staged", "waiting", "stopped"}


    def evaluate_states(self):

        evaluate_kinematics(self)

        self.integrated.value = self.integrated_from(
            self.position.value,
            self.velocity.value,
            self.attitude.value,
            self.angular_velocity.value,
        )


    def integrated_from(self, position, velocity, attitude, omega):
        """What is integrated, for a given motion: momentum, angular momentum, position and attitude."""

        return np.concatenate((
            momentum_from(self, velocity, attitude, omega),
            placement(self, position, attitude),
        ))


    def held_rate(self):
        """What makes the body move along with another one before its stage, and stay still after it."""

        if self.waiting.value > 0.5:
            held = self.staged.value
        else:
            held = self.integrated_from(
                self.position.previous,
                self.velocity.previous,
                self.attitude.previous,
                self.angular_velocity.previous,
            )

        dt = self.network.time.value - self.network.time.previous

        return (held - self.integrated.previous) / dt if dt > 0.0 else np.zeros(13)


    @property
    def dynamics(self):

        if self.waiting.value > 0.5 or self.stopped.value > 0.5:
            rate = self.held_rate()
        else:
            rate = np.concatenate((momentum_rate(self), placement_rate(self)))

        return (
            [(self.velocity[i], self.integrated[i], rate[i]) for i in range(3)]
            + [(self.angular_velocity[i], self.integrated[i + 3], rate[i + 3]) for i in range(3)]
            + [(self.position[i], self.integrated[i + 6], rate[i + 6]) for i in range(3)]
            + [(self.attitude[i], self.integrated[i + 9], rate[i + 9]) for i in range(4)]
        )
