import numpy as np
from fullflow import (
    Component,
    Network,
    State,
)


class Stage(Component):
    """One Body becoming others in the middle of a flight, such as when a booster separates.

    previous        the Body that stops when the stage starts
    bodies          the ones that fly on from there. Until then they ride along with it.
    start           the stage starts when this becomes 1, and never goes back

    Each body starts with the position, velocity, attitude and angular velocity of the previous one.
    How it flies on depends on its own inertia and loads.

    The CAD of every body needs the same origin and axes, so that they line up."""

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

    def evaluate_states(self):

        started = 1.0 if self.start.value >= 0.5 else self.started.previous

        self.started.value = started
        self.previous.stopped.value = started

        for body in self.bodies:
            body.riding.value = 1.0 - started
            body.ride.value = np.concatenate((
                self.previous.position.value,
                self.previous.velocity.value,
                self.previous.attitude.value,
                self.previous.angular_velocity.value,
            ))
