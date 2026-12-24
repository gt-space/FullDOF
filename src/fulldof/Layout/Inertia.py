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
    in body axes [kg m^2].

    The first moment rate is how fast mass times center of gravity is changing [kg m/s], and the
    internal angular momentum is from anything that turns or swirls inside the vehicle, about the
    origin [kg m^2/s]. A mass that knows these has them as first_moment_rate and
    internal_angular_momentum. For one that does not, the first is worked out from its mass and
    center of gravity, and the second is taken as zero."""

    def __init__(
        self,
        name: str,
        network: Network,
        masses: list[Component],
        mass: State = None,
        center_of_gravity: StateArray[3] = None,
        inertia: StateArray[3, 3] = None,
        first_moment_rate: State = None,
        internal_angular_momentum: State = None,
    ):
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

        first_moment_rate = np.zeros(3)
        internal_angular_momentum = np.zeros(3)

        for item in self.masses:

            if hasattr(item, "first_moment_rate"):
                first_moment_rate = first_moment_rate + item.first_moment_rate.value
            else:
                first_moment_rate = first_moment_rate + (
                    item.mass.derivative.value * item.center_of_gravity.value
                    + item.mass.value * item.center_of_gravity.derivative.value
                )

            if hasattr(item, "internal_angular_momentum"):
                internal_angular_momentum = internal_angular_momentum + item.internal_angular_momentum.value

        self.first_moment_rate.value = first_moment_rate
        self.internal_angular_momentum.value = internal_angular_momentum


# ---- Inertia of a Mass Away From the Point It Is Measured About ---- #
def offset_inertia(mass, offset):
    return mass * (offset @ offset * np.eye(3) - np.outer(offset, offset))
