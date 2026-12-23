from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)

from .Shape import Shape


class Part(Component):
    """Gives a Shape its mass.

    The mass is spread evenly over the whole Shape, so use one Part for each material. It can be
    a known mass, or a density times the volume of the Shape. The cg is in the body frame, and the
    inertia is about that cg."""

    def __init__(
        self,
        name: str,
        network: Network,
        shape: Shape,
        mass: State,
        cg: StateArray = None,
        inertia: State = None,
    ):
        self.setup()

    def evaluate_states(self):

        density = self.mass.value / self.shape.volume

        self.cg.value = self.shape.center
        self.inertia.value = density * self.shape.inertia
