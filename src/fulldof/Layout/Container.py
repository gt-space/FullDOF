from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)


class Container(Component):
    """Empty space inside of a Layout, divided into elements.

    volume                      [m^3]
    center                      in the body frame [m]

    elements                    center of each element, in the body frame [m]
    element_volume              [m^3]
    element_inertia_per_mass    about its own center, in body axes [m^2]
    neighbors                   the pairs of elements that touch, by their number
    neighbor_area               open area between each pair [m^2]

    The elements stay as they are, so they are not saved with the results."""

    def __init__(
        self,
        name: str,
        network: Network,
        volume: State,
        center: StateArray[3],
        elements: State = None,
        element_volume: State = None,
        element_inertia_per_mass: State = None,
        neighbors: State = None,
        neighbor_area: State = None,
    ):
        self.setup()

    @property
    def ignored_export_attributes(self):
        return {"elements", "element_volume", "element_inertia_per_mass", "neighbors", "neighbor_area"}
