import numpy as np
from fullflow import (
    Component,
    Network,
    State,
)


class NormalForce(Component):
    """Sideways force at each station, pointing the way the air is blowing across the body.

    It has a part proportional to angle of attack and a viscous part that grows with sin^2.
    Beyond maximum_angle the linear part is held, because the map has no data there."""

    def __init__(
        self,
        name: str,
        network: Network,
        slope: State,
        crossflow_share: State,
        crossflow_mach_table: State,
        crossflow_coefficient_table: State,
        maximum_angle: State,
        mach_number: State,
        dynamic_pressure: State,
        reference_area: State,
        crossflow_velocity: State,
        angle_of_attack: State,
        force: State = None,
    ):
        self.setup()

    def evaluate_states(self):

        angle = self.angle_of_attack.value
        sine = np.sin(angle)

        # The last limit brings the force back to zero when the air comes from directly behind
        linear_angle = np.minimum(np.minimum(angle, self.maximum_angle.value), np.pi - angle)
        crossflow = np.interp(
            self.mach_number.value * sine,
            self.crossflow_mach_table.value,
            self.crossflow_coefficient_table.value,
        )

        coefficient = self.slope.value * linear_angle + self.crossflow_share.value * crossflow * sine**2
        magnitude = self.dynamic_pressure.value * self.reference_area.value * coefficient

        # The velocity is the vehicle's through the air, so the force opposes it
        speed = np.linalg.norm(self.crossflow_velocity.value, axis=1)
        self.force.value = -(magnitude / np.where(speed > 0.0, speed, 1.0))[:, None] * self.crossflow_velocity.value
