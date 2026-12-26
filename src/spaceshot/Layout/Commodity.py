import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)


class Commodity(Component):
    """Something inside the vehicle, such as a liquid, a gas, a grain or sloshing mass.

    It is described by how much there is and where it is, and all of it can change during a run.

    center_of_gravity       in the body frame
    inertia_per_mass        about its center of gravity, in body axes. Zero is a single point.
    inertia                 about its center of gravity, in body axes"""

    def __init__(
        self,
        name: str,
        network: Network,
        mass: State,
        center_of_gravity: StateArray[3],
        inertia_per_mass: StateArray[3, 3] = np.zeros((3, 3)),
        inertia: StateArray[3, 3] = None,
    ):
        self.setup()

    def evaluate_states(self):
        self.inertia.value = self.mass.value * self.inertia_per_mass.value
