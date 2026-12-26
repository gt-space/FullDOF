from fullflow import (
    Component,
    Network,
    State,
)

from .Kinetics import joined_motion


class Stage(Component):
    """Bodies becoming others in the middle of a run, such as one that splits or several that join.

    previous        the Body that stops when the stage starts, or a list of them
    bodies          the ones that carry on from there. Until then they move along with it.
    start           the stage starts when this becomes 1, and never goes back

    Each body starts with the position, velocity, attitude and angular velocity of the previous one.
    How it moves after that depends on its own inertia and forces.

    When several join, they line up with the attitude of the first one, and their total momentum and
    angular momentum stay the same. The stage has to start when they are where they fit together.

    Every body needs the same body origin and axes, so that they line up. For those that join, this
    is where each one sits once they are together."""

    def __init__(
        self,
        name: str,
        network: Network,
        previous: list[Component],
        bodies: list[Component],
        start: State,
        started: State = 0.0,
    ):
        self.setup()

        if isinstance(previous, Component):
            self.previous = [previous]

        # The solver cannot jump to a very different motion, so the bodies begin with a close one
        for body in self.bodies:
            body.position.value = self.previous[0].position.value
            body.velocity.value = self.previous[0].velocity.value
            body.attitude.value = self.previous[0].attitude.value
            body.angular_velocity.value = self.previous[0].angular_velocity.value

    def evaluate_states(self):

        started = 1.0 if self.start.value >= 0.5 else self.started.previous
        self.started.value = started

        for body in self.previous:
            body.stopped.value = started

        # Until then, the bodies move along with the previous ones
        position, velocity, attitude, omega = joined_motion(self.previous)

        for body in self.bodies:
            body.free.value = started
            body.staged.value = body.integrated_from(position, velocity, attitude, omega)
