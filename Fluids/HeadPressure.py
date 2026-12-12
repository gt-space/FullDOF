import numpy as np
from fullflow import (
    Component, 
    Network, 
    State, 
    StateArray
)


# TODO(saaketh, 2027-01-10): Revisit head pressure.
class HeadPressure(Component):

    def __init__(
        self,
        name: str,
        network: Network,
        position_body: State,
        density: State,
        settling_direction: StateArray,
        effective_acceleration: StateArray,
        surface_offset: State,
        delta_pressure: State = None,
    ):
        self.setup()

    def evaluate_states(self):
        n = self.settling_direction.value
        n = n / np.linalg.norm(n)
        a = np.linalg.norm(self.effective_acceleration.value)
        h = np.maximum(0.0, np.dot(n, self.position_body.value) - self.surface_offset.value)
        self.delta_pressure.value = self.density.value * a * h