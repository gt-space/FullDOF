import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)


class Inertia(Component):
    """Mass, center of gravity and inertia of the whole vehicle, at this moment.

    The masses are a list of anything with a mass, center_of_gravity and inertia, such as a Layout,
    a draining tank or a payload. Any of them can change during the flight.

    The center of gravity is in the body frame [m]. Each inertia is about its own center of gravity,
    in body axes [kg m^2]."""

    def __init__(
        self,
        name: str,
        network: Network,
        masses: list[Component],
        mass: State = None,
        center_of_gravity: StateArray = None,
        inertia: State = None,
    ):
        if center_of_gravity is None:
            center_of_gravity = StateArray([State(), State(), State()])

        self.setup()

    def evaluate_states(self):

        mass = 0.0
        first_moment = np.zeros(3)

        for item in self.masses:
            mass = mass + item.mass.value
            first_moment = first_moment + item.mass.value * item.center_of_gravity.value

        center_of_gravity = first_moment / mass
        inertia = np.zeros((3, 3))

        for item in self.masses:
            offset = item.center_of_gravity.value - center_of_gravity
            inertia = inertia + item.inertia.value + offset_inertia(item.mass.value, offset)

        self.mass.value = mass
        self.center_of_gravity.value = center_of_gravity
        self.inertia.value = inertia


# ---- Inertia of a Mass Away From the Point It Is Measured About ---- #
def offset_inertia(mass, offset):
    return mass * (offset @ offset * np.eye(3) - np.outer(offset, offset))
