import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)

from .Filling import element_width, fill


class BurningGrain(Component):
    """Solid propellant that burns outward from a hole through its middle, and in from its ends.

    mass            that is left
    initial_mass    before it burns
    axis            the way that the hole goes, in body axes
    open_ends       1 if the ends burn, and 0 if they are covered

    masses          in each element"""

    def __init__(
        self,
        name: str,
        network: Network,
        container: Component,
        mass: State,
        initial_mass: State,
        axis: StateArray[3],
        open_ends: State = 1.0,
        masses: State = None,
    ):
        self.setup()

    @property
    def ignored_export_attributes(self):
        return {"masses"}

    def evaluate_states(self):

        container = self.container
        volumes = container.element_volume.value
        axis = self.axis.value / np.linalg.norm(self.axis.value)

        offsets = container.elements.value - container.center.value
        along = offsets @ axis
        radius = np.linalg.norm(offsets - np.outer(along, axis), axis=1)

        # How far each element is from the surface that burns
        distance = radius - radius.min()

        if self.open_ends.value > 0.5:
            distance = np.minimum(distance, np.minimum(along - along.min(), along.max() - along))

        left = self.mass.value / self.initial_mass.value
        width = max(element_width(container, direction) for direction in np.eye(3))
        filled, _ = fill(left * volumes.sum(), volumes, distance, width)

        self.masses.value = self.initial_mass.value / volumes.sum() * filled * volumes
