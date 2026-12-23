from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)


class Part(Component):
    """One part of a Layout. You get these from a Layout and do not make them yourself.

    The center is the center of its volume, in the body frame [m]. The inertia is about that
    center, for a density of one [m^5]. The mass is empty until you give it one.

    The slices are the same part cut across the x axis, from aft to fore. They say how it is spread
    out along the vehicle, which is what a fluid level or a beam needs. Slice i is between edges i
    and i + 1, and each one has its own volume, center and inertia. They stay where the CAD has
    them, even if you move the center."""

    def __init__(
        self,
        name: str,
        network: Network,
        volume: State,
        center: StateArray,
        inertia_per_density: State,
        slice_edges: State,
        slice_volumes: State,
        slice_centers: State,
        slice_inertias_per_density: State,
        mass: State = None,
    ):
        self.setup()
