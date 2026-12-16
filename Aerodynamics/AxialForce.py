import numpy as np
from fullflow import (
    Component,
    Network,
    State,
)


class AxialForce(Component):
    """Drag along the body axis at each station.

    A firing engine fills in the low pressure behind the base, which removes power_on_credit from
    the last station. Beyond maximum_angle the force fades and reverses as the vehicle turns
    around, so that it always opposes the motion."""

    def __init__(
        self,
        name: str,
        network: Network,
        coefficient: State,
        power_on_credit: State,
        power_on: State,
        drag_multiplier: State,
        maximum_angle: State,
        dynamic_pressure: State,
        reference_area: State,
        body_axis: State,
        angle_of_attack: State,
        force: State = None,
    ):
        self.setup()

    def evaluate_states(self):

        cosine = np.cos(self.angle_of_attack.value)
        limit = np.cos(self.maximum_angle.value)
        angle_factor = 1.0 / cosine**2 if cosine >= limit else cosine / limit**3

        coefficient = np.array(self.coefficient.value)
        coefficient[-1] -= self.power_on.value * self.power_on_credit.value

        magnitude = (
            self.dynamic_pressure.value
            * self.reference_area.value
            * self.drag_multiplier.value
            * angle_factor
            * coefficient
        )

        self.force.value = -np.outer(magnitude, self.body_axis.value)
