from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)


class Container(Component):
    """Empty space inside of a Layout, divided into elements.

    volume                      of all of it
    center                      in the body frame

    elements                    center of each element, in the body frame
    element_volume              of each element
    element_inertia_per_mass    of each element about its own center, in body axes

    The elements stay as they are, so they are not saved with the results."""

    def __init__(
        self,
        name: str,
        network: Network,
        volume: State,
        center: StateArray[3],
        elements: State,
        element_volume: State,
        element_inertia_per_mass: State,
    ):
        self.setup()

    @property
    def ignored_export_attributes(self):
        return {"elements", "element_volume", "element_inertia_per_mass"}
