import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)


class Resultant(Component):
    """Total force of a set of point loads, and their total moment about the body origin."""

    def __init__(
        self,
        name: str,
        network: Network,
        position: State,
        load: State,
        force: StateArray,
        moment: StateArray,
    ):
        self.setup()

    def evaluate_states(self):
        self.force.value = self.load.value.sum(axis=0)
        self.moment.value = np.cross(self.position.value, self.load.value).sum(axis=0)
