import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)

from .Kinematics import evaluate_kinematics, placement, placement_rate
from .Kinetics import momentum_from, momentum_inside, momentum_rate


class Body(Component):
    """A rigid object with six degrees of freedom, moved by the forces on it.

    To put one on it, make a Force with this as its body. Nothing else acts on it.

    Use any units that go together, such as kg, m, s and N, or slug, ft, s and lbf. Angles are in
    radians.

    inertia             an Inertia or a Layout

    Where it is and how it moves. What you give these is the start:

    position            of the body origin, in the launch frame
    velocity            of the body origin, in the launch frame
    attitude            quaternion from body axes to launch axes, scalar first
    angular_velocity    in body axes [rad/s]
    free                1 lets the forces move it, and 0 holds it still. A Stage sets this for its bodies.

    Worked out from those:

    velocity_body               in body axes
    body_to_launch              matrix from body axes to launch axes
    center_of_gravity_position  in the launch frame

    The acceleration of the body origin is velocity.derivative."""

    def __init__(
        self,
        name: str,
        network: Network,
        inertia: Component,
        position: StateArray[3] = (0.0, 0.0, 0.0),
        velocity: StateArray[3] = (0.0, 0.0, 0.0),
        attitude: StateArray[4] = (1.0, 0.0, 0.0, 0.0),
        angular_velocity: StateArray[3] = (0.0, 0.0, 0.0),
        free: State = 1.0,
        velocity_body: StateArray[3] = None,
        body_to_launch: StateArray[3, 3] = None,
        center_of_gravity_position: StateArray[3] = None,
        integrated: StateArray[13] = None,
        inside: StateArray[6] = None,
        absorbed: StateArray[6] = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
        staged: State = None,
        stopped: State = 0.0,
    ):
        self.setup()
        self.forces = []

    @property
    def ignored_export_attributes(self):
        return {"integrated", "inside", "absorbed", "staged", "stopped"}


    def evaluate_states(self):

        evaluate_kinematics(self)

        self.inside.value = momentum_inside(self)

        # Whatever holds the body takes the push of mass that starts or stops moving inside of it
        if self.is_free():
            self.absorbed.value = self.absorbed.previous
        else:
            self.absorbed.value = self.absorbed.previous + self.inside.value - self.inside.previous

        self.integrated.value = self.integrated_from(
            self.position.value,
            self.velocity.value,
            self.attitude.value,
            self.angular_velocity.value,
        )


    def integrated_from(self, position, velocity, attitude, omega):
        """What is integrated, for a given motion: momentum, angular momentum, position and attitude."""

        return np.concatenate((
            momentum_from(self, velocity, attitude, omega) - self.absorbed.value,
            placement(self, position, attitude),
        ))


    def is_free(self):
        return self.free.value > 0.5 and self.stopped.value < 0.5


    def held_rate(self):
        """What keeps the body still, or moving along with another one until its stage starts."""

        if self.staged.is_assigned and self.stopped.value < 0.5:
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

        if self.is_free():
            rate = np.concatenate((momentum_rate(self), placement_rate(self)))
        else:
            rate = self.held_rate()

        return (
            [(self.velocity[i], self.integrated[i], rate[i]) for i in range(3)]
            + [(self.angular_velocity[i], self.integrated[i + 3], rate[i + 3]) for i in range(3)]
            + [(self.position[i], self.integrated[i + 6], rate[i + 6]) for i in range(3)]
            + [(self.attitude[i], self.integrated[i + 9], rate[i + 9]) for i in range(4)]
        )
