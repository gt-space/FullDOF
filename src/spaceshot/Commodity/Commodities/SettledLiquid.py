import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)

from .Filling import element_width, fill


class SettledLiquid(Component):
    """Liquid that rests flat at one end of its container.

    direction       the way it settles, in body axes

    masses          in each element
    filled          how much of each element has liquid in it, from 0 to 1
    depth           from the surface to the lowest point of the container"""

    def __init__(
        self,
        name: str,
        network: Network,
        container: Component,
        mass: State,
        density: State,
        direction: StateArray[3],
        masses: State = None,
        filled: State = None,
        depth: State = None,
    ):
        self.setup()

    @property
    def ignored_export_attributes(self):
        return {"masses", "filled"}

    def evaluate_states(self):

        container = self.container
        volumes = container.element_volume.value
        volume = self.mass.value / self.density.value

        if volume > volumes.sum() * (1.0 + 1e-9):
            raise ValueError(f"{self.name} takes up {volume:.6g}, and {container.name} only holds {volumes.sum():.6g}")

        direction = self.direction.value / np.linalg.norm(self.direction.value)
        height = container.elements.value @ direction
        width = element_width(container, direction)

        filled, surface = fill(volume, volumes, height, width)
        lowest = height.max() + 0.5 * width
        highest = height.min() - 0.5 * width

        self.filled.value = filled
        self.masses.value = self.density.value * filled * volumes
        self.depth.value = lowest - min(max(surface, highest), lowest)
