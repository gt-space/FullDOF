import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)


class Parachute(Component):
    """The drag of a parachute, or of anything else that only slows a body down.

    position        where it is attached, in the body frame
    drag_area       drag coefficient times area
    opening         how open it is, from 0 to 1. This is a fraction of the drag area.

    force           in body axes"""

    def __init__(
        self,
        name: str,
        network: Network,
        freestream: Component,
        position: StateArray[3],
        drag_area: State,
        opening: State = 1.0,
        force: StateArray[3] = None,
    ):
        self.setup()

    def evaluate_states(self):

        velocity = self.freestream.velocities_at(self.position.value)
        speed = np.sqrt(velocity @ velocity)

        self.force.value = (
            -0.5 * self.freestream.density.value
            * self.opening.value * self.drag_area.value
            * speed * velocity
        )
