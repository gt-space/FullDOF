import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)

from .Filling import liquid_masses


class SettledLiquid(Component):
    """Liquid that rests flat at one end of its container. This is a motion for a Commodity.

    container       the Container it is in
    mass            of the liquid
    density         of the liquid
    direction       the way it settles, in body axes. This is toward the tail unless you change it.
    gas_mass        of whatever fills the rest of the container, if there is any

    masses          in each element
    depth           from the surface to the lowest point of the container"""

    def __init__(
        self,
        name: str,
        network: Network,
        container: Component,
        mass: State,
        density: State,
        direction: StateArray[3] = (-1.0, 0.0, 0.0),
        gas_mass: State = 0.0,
        masses: State = None,
        depth: State = None,
    ):
        self.setup()

    @property
    def ignored_export_attributes(self):
        return {"masses"}


    def evaluate_states(self):

        direction = self.direction.value
        direction = direction / np.sqrt(direction @ direction)

        self.masses.value, self.depth.value = liquid_masses(
            self.container, direction, self.mass.value, self.density.value, self.gas_mass.value
        )
