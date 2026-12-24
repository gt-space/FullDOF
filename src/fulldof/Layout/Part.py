import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)

from fulldof.Dynamics.Frames import rotation_to_angular_velocity, rotation_to_matrix


class Part(Component):
    """One part of a Layout, which can be moved during the flight.

    The volume [m^3], center [m] and material are how it was drawn. Its mass [kg] can be changed.

    To move it, change these. They are all zero to begin with:

        rotation        how far it has turned about the body x, y and z axes [rad]
        pivot           the point it turns about, in the body frame [m]. This stays still.
        displacement    how far it has slid along the body x, y and z axes [m]

    The center of gravity [m] and inertia [kg m^2] are where it is now, in body axes, with the
    inertia about its own center of gravity.

    A part that turns about more than one axis turns about one line in space, whose direction and
    size are the three rotations together."""

    def __init__(
        self,
        name: str,
        network: Network,
        volume: State,
        center: StateArray[3],
        inertia_per_mass: State,
        material: State,
        mass: State,
        rotation: StateArray[3] = (0.0, 0.0, 0.0),
        pivot: StateArray[3] = (0.0, 0.0, 0.0),
        displacement: StateArray[3] = (0.0, 0.0, 0.0),
        center_of_gravity: StateArray[3] = None,
        inertia: StateArray[3, 3] = None,
        first_moment_rate: State = None,
        internal_angular_momentum: State = None,
    ):
        self.setup()

    @property
    def ignored_export_attributes(self):
        return {"inertia_per_mass", "first_moment_rate", "internal_angular_momentum"}

    def evaluate_states(self):

        self.place()

        omega = rotation_to_angular_velocity(self.rotation.value, self.rotation.derivative.value)
        center_of_gravity = self.center_of_gravity.value
        arm = center_of_gravity - self.pivot.value - self.displacement.value
        momentum = self.mass.value * (np.cross(omega, arm) + self.displacement.derivative.value)

        self.first_moment_rate.value = momentum
        self.internal_angular_momentum.value = self.inertia.value @ omega + np.cross(center_of_gravity, momentum)


    def place(self):
        """Work out where the part is now."""

        turn = rotation_to_matrix(self.rotation.value)
        pivot = self.pivot.value

        self.center_of_gravity.value = pivot + self.displacement.value + turn @ (self.center.value - pivot)
        self.inertia.value = self.mass.value * turn @ self.inertia_per_mass.value @ turn.T
