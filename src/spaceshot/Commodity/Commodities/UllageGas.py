from fullflow import (
    Component,
    Network,
    State,
)


class UllageGas(Component):
    """Gas that is spread evenly over the part of a container without liquid.

    filled      how much of each element has liquid in it, from 0 to 1

    masses      in each element"""

    def __init__(
        self,
        name: str,
        network: Network,
        container: Component,
        mass: State,
        filled: State,
        masses: State = None,
    ):
        self.setup()

    @property
    def ignored_export_attributes(self):
        return {"masses"}

    def evaluate_states(self):

        volumes = self.container.element_volume.value

        # A little everywhere, so that it still has a place when the container is full
        empty = (1.0 - self.filled.value + 1e-12) * volumes

        self.masses.value = self.mass.value * empty / empty.sum()
