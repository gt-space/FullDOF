import numpy as np
from fullflow import (
    Component,
    Network,
    State,
)

from .Filling import element_sizes, find_level


class BurningGrain(Component):
    """Solid propellant that burns away from its surface. This is a motion for a Commodity.

    The grain burns outward from a hole along the body x axis, and from both of its ends unless they
    are covered. Make one for every grain of a motor.

    container           the Container that has the shape of the grain, with its hole
    propellant_mass     before it burns
    mass_flow           how fast it burns
    open_ends           1 if the ends burn too, and 0 if they are covered

    burned_mass         so far
    mass                that is left
    masses              in each element"""

    def __init__(
        self,
        name: str,
        network: Network,
        container: Component,
        propellant_mass: State,
        mass_flow: State,
        open_ends: State = 1.0,
        burned_mass: State = 0.0,
        mass: State = None,
        masses: State = None,
    ):
        self.setup()

    @property
    def ignored_export_attributes(self):
        return {"masses"}


    def evaluate_states(self):

        propellant_mass = self.propellant_mass.value
        mass = min(max(propellant_mass - self.burned_mass.value, 0.0), propellant_mass)

        volumes = self.container.element_volume.value
        volume = volumes.sum()

        distances, width = self._distances()
        _, shares = find_level(volume * mass / propellant_mass, distances, width, volumes)

        self.mass.value = mass
        self.masses.value = propellant_mass / volume * shares * volumes


    def _distances(self):
        """How far each element is from the surface that burns, so that the closest ones go first."""

        elements = self.container.elements.value
        center = self.container.center.value
        sizes = element_sizes(self.container)

        radius = np.sqrt((elements[:, 1] - center[1])**2 + (elements[:, 2] - center[2])**2)
        distances = radius - radius.min()

        if self.open_ends.value > 0.5:
            x = elements[:, 0]
            distances = np.minimum(distances, np.minimum(x - x.min(), x.max() - x))

        return distances, sizes.max()


    @property
    def dynamics(self):
        return [(self.burned_mass, self.mass_flow)]
