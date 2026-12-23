import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)


class Inertia(Component):
    """Mass, center of gravity and inertia of the whole vehicle.

    The dry values are for everything that does not change. The parts are added to them, and can be
    anything with a mass, volume, center and inertia_per_density, so leave those out of the dry
    values. Either one can be left out.

    Centers of gravity are in the body frame [m]. Each inertia is about its own center of gravity,
    in body axes [kg m^2]."""

    def __init__(
        self,
        name: str,
        network: Network,
        dry_mass: State = 0.0,
        dry_center_of_gravity: StateArray = (0.0, 0.0, 0.0),
        dry_inertia: State = 0.0,
        parts: list[Component] = (),
        mass: State = None,
        center_of_gravity: StateArray = None,
        inertia: State = None,
    ):
        self.setup()

    def evaluate_states(self):

        dry_mass = self.dry_mass.value
        dry_center = np.asarray(self.dry_center_of_gravity.value)

        # ---- Mass and Center of Gravity ---- #
        mass = dry_mass
        first_moment = dry_mass * dry_center

        for part in self.parts:
            mass = mass + part.mass.value
            first_moment = first_moment + part.mass.value * np.asarray(part.center.value)

        if not mass > 0.0:
            raise ValueError(f"{self.network.name} has no mass. Give {self.name} a dry mass or some parts.")

        center_of_gravity = first_moment / mass

        # ---- Inertia ---- #
        offset = dry_center - center_of_gravity
        inertia = np.zeros((3, 3)) + self.dry_inertia.value + offset_inertia(dry_mass, offset)

        for part in self.parts:
            density = part.mass.value / part.volume.value
            offset = np.asarray(part.center.value) - center_of_gravity
            inertia = inertia + density * part.inertia_per_density.value + offset_inertia(part.mass.value, offset)

        self.mass.value = mass
        self.center_of_gravity.value = center_of_gravity
        self.inertia.value = inertia


# ---- Inertia of a Mass Away From the Point It Is Measured About ---- #
def offset_inertia(mass, offset):
    return mass * (offset @ offset * np.eye(3) - np.outer(offset, offset))
