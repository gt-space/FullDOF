import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)


class Inertia(Component):
    """Mass, center of gravity and inertia of several masses together, at this moment.

    The masses are a list of anything with a mass, center_of_gravity and inertia, such as a Layout,
    or a liquid or a grain of your own. Any of them can change and move during a run. The center of
    gravity of each one is in the body frame, and its inertia is about that, in body axes.

    center_of_gravity           of all of them, in the body frame
    inertia                     about that center of gravity

    The rest is for the dynamics, and is about the reference point. That is a point that stays where
    it is on the body, near the center of gravity, such as the dry center of gravity:

    first_moment                mass times how far the center of gravity is from the reference point
    inertia_about_reference
    internal_angular_momentum   of whatever moves inside

    The last one is worked out from how the center of gravity of each mass moves. A mass that also
    swirls or turns by itself has to give all of its own, about the body origin, as a State called
    internal_angular_momentum."""

    def __init__(
        self,
        name: str,
        network: Network,
        masses: list[Component],
        reference_point: StateArray[3] = (0.0, 0.0, 0.0),
        mass: State = None,
        center_of_gravity: StateArray[3] = None,
        inertia: StateArray[3, 3] = None,
        first_moment: StateArray[3] = None,
        inertia_about_reference: StateArray[3, 3] = None,
        internal_angular_momentum: StateArray[3] = None,
    ):
        self.setup()

    def evaluate_states(self):

        reference = self.reference_point.value

        m = 0.0
        h = np.zeros(3)
        I = np.zeros((3, 3))
        K = np.zeros(3)

        for item in self.masses:

            mass = item.mass.value
            center = item.center_of_gravity.value - reference
            momentum = mass * item.center_of_gravity.derivative.value

            m = m + mass
            h = h + mass * center
            I = I + item.inertia.value + offset_inertia(mass, center)

            if hasattr(item, "internal_angular_momentum"):
                K = K + item.internal_angular_momentum.value - np.cross(reference, momentum)
            else:
                K = K + np.cross(center, momentum)

        self.mass.value = m
        self.center_of_gravity.value = reference + h / m
        self.inertia.value = I - offset_inertia(m, h / m)
        self.first_moment.value = h
        self.inertia_about_reference.value = I
        self.internal_angular_momentum.value = K


# ---- Inertia of a Mass Away From the Point It Is Measured About ---- #
def offset_inertia(mass, offset):
    return mass * (offset @ offset * np.eye(3) - np.outer(offset, offset))
