import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)


class Commodity(Component):
    """Anything that moves, drains, fills or burns inside of a body, as many small masses.

    How it moves is up to you. This adds it up, so that it can go into an Inertia.

    masses              of each element, or of one by itself [kg]
    positions           of each element, in the body frame [m]
    inertias_per_mass   of each element about its own center, in body axes [m^2]. Without it, each
                        one is a point.
    velocities          of what is in each element, in body axes and compared to the body [m/s].
                        Without it, what goes from one element to another is taken to move together
                        as one. Give it for anything that swirls.

    The masses and the positions can both change during a run. They have to change smoothly. These
    four are not saved with the results, because there can be many. Track them to save them.

    The mass, center of gravity and inertia are for all of it together. The first moment rate and
    the internal angular momentum come from how it moves inside, and are about the body origin."""

    def __init__(
        self,
        name: str,
        network: Network,
        masses: State,
        positions: State,
        inertias_per_mass: State = 0.0,
        velocities: State = None,
        mass: State = None,
        center_of_gravity: StateArray[3] = None,
        inertia: StateArray[3, 3] = None,
        first_moment_rate: State = None,
        internal_angular_momentum: State = None,
    ):
        self.setup()

    @property
    def ignored_export_attributes(self):
        return {"masses", "positions", "inertias_per_mass", "velocities"}

    def evaluate_states(self):

        masses = np.asarray(self.masses.value, dtype=float).reshape(-1)
        positions = np.asarray(self.positions.value, dtype=float).reshape(-1, 3)
        mass = masses.sum()

        # An empty one has no center of gravity, so it is put in the middle
        center_of_gravity = masses @ positions / mass if mass > 0.0 else positions.mean(axis=0)
        offsets = positions - center_of_gravity
        squared = (offsets * offsets).sum(axis=1)

        self.mass.value = mass
        self.center_of_gravity.value = center_of_gravity
        self.inertia.value = (
            (masses @ squared) * np.eye(3)
            - (offsets * masses[:, None]).T @ offsets
            + (masses[:, None, None] * self.inertias_per_mass.value).sum(axis=0)
        )

        # Mass that comes and goes in each element, and elements that move
        rates = np.asarray(self.masses.derivative.value, dtype=float).reshape(-1)
        momenta = masses[:, None] * np.asarray(self.positions.derivative.value, dtype=float).reshape(-1, 3)

        self.first_moment_rate.value = rates @ positions + momenta.sum(axis=0)

        if self.velocities.is_assigned:
            self.internal_angular_momentum.value = np.cross(positions, masses[:, None] * self.velocities.value).sum(axis=0)
        else:
            self.internal_angular_momentum.value = (
                np.cross(center_of_gravity, rates @ offsets)
                + np.cross(positions, momenta).sum(axis=0)
            )
