import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)

from .Part import Part


class Inertia(Component):
    """Mass, center of gravity and inertia of the whole vehicle.

    The dry values are for everything that is not kept track of by itself. Any part of the Layout
    that has been given a mass is added to them, so leave those parts out of the dry values.

    Centers of gravity are in the body frame [m]. Each inertia is about its own center of gravity,
    in body axes [kg m^2]."""

    def __init__(
        self,
        name: str,
        network: Network,
        dry_mass: State = 0.0,
        dry_center_of_gravity: StateArray = (0.0, 0.0, 0.0),
        dry_inertia: State = 0.0,
        mass: State = None,
        center_of_gravity: StateArray = None,
        inertia: State = None,
    ):
        self.setup()

    @property
    def parts(self):
        """Parts on the vehicle that have been given a mass."""
        return tuple(
            component
            for component in self.network.component_list
            if isinstance(component, Part) and component.mass.is_assigned
        )

    def evaluate_states(self):

        dry_mass = self.dry_mass.value
        dry_center = np.asarray(self.dry_center_of_gravity.value)
        parts = self.parts

        # ---- Mass and Center of Gravity ---- #
        mass = dry_mass
        first_moment = dry_mass * dry_center

        for part in parts:
            mass = mass + part.mass.value
            first_moment = first_moment + part.mass.value * np.asarray(part.center.value)

        if not mass > 0.0:
            raise ValueError(f"{self.network.name} has no mass. Set dry_mass on {self.name}, or the mass of a part.")

        center_of_gravity = first_moment / mass

        # ---- Inertia ---- #
        offset = dry_center - center_of_gravity
        inertia = np.zeros((3, 3)) + self.dry_inertia.value + offset_inertia(dry_mass, offset)

        for part in parts:
            density = part.mass.value / part.volume.value
            offset = np.asarray(part.center.value) - center_of_gravity
            inertia = inertia + density * part.inertia_per_density.value + offset_inertia(part.mass.value, offset)

        self.mass.value = mass
        self.center_of_gravity.value = center_of_gravity
        self.inertia.value = inertia


# ---- Inertia of a Mass Away From the Point It Is Measured About ---- #
def offset_inertia(mass, offset):
    return mass * (offset @ offset * np.eye(3) - np.outer(offset, offset))
