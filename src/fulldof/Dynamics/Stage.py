from fullflow import (
    Component,
    Network,
    State,
)


class Stage(Component):
    """One Body becoming others in the middle of a run.

    previous        the Body that stops when the stage starts
    bodies          the ones that carry on from there. Until then they move along with it.
    start           the stage starts when this becomes 1, and never goes back

    Each body starts with the position, velocity, attitude and angular velocity of the previous one.
    How it moves after that depends on its own inertia and loads.

    Every body needs the same body origin and axes, so that they line up."""

    def __init__(
        self,
        name: str,
        network: Network,
        previous: Component,
        bodies: list[Component],
        start: State,
        started: State = 0.0,
    ):
        self.setup()

        # The solver cannot jump to a very different motion, so the bodies begin with the right one
        for body in self.bodies:
            body.position.value = self.previous.position.value
            body.velocity.value = self.previous.velocity.value
            body.attitude.value = self.previous.attitude.value
            body.angular_velocity.value = self.previous.angular_velocity.value

    def evaluate_states(self):

        previous = self.previous
        started = 1.0 if self.start.value >= 0.5 else self.started.previous

        self.started.value = started
        previous.stopped.value = started

        # Until then, the bodies move along with the previous one
        for body in self.bodies:
            body.free.value = started
            body.staged.value = body.integrated_from(
                previous.position.value,
                previous.velocity.value,
                previous.attitude.value,
                previous.angular_velocity.value,
            )
