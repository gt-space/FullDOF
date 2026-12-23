import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)

from .Part import Part


class Inertia(Component):
    """Mass, cg and inertia of the whole vehicle.

    It adds up every Part on the vehicle, including any component made by subclassing Part. The cg
    is in the body frame, and the inertia is about that cg."""

    def __init__(
        self,
        name: str,
        network: Network,
        mass: State = None,
        cg: StateArray = None,
        inertia: State = None,
    ):
        self.setup()

    @property
    def parts(self):
        return tuple(c for c in self.network.component_list if isinstance(c, Part))

    def evaluate_states(self):

        mass = 0.0
        first_moment = np.zeros(3)

        for part in self.parts:
            mass = mass + part.mass.value
            first_moment = first_moment + part.mass.value * np.asarray(part.cg.value)

        if not mass > 0.0:
            raise ValueError(f"{self.network.name} has no mass. Attach a Part to it.")

        cg = first_moment / mass
        inertia = np.zeros((3, 3))

        for part in self.parts:
            r = np.asarray(part.cg.value) - cg
            inertia = inertia + part.inertia.value + part.mass.value * (r @ r * np.eye(3) - np.outer(r, r))

        self.mass.value = mass
        self.cg.value = cg
        self.inertia.value = inertia
