import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)


class Commodity(Component):
    """Anything that moves, drains, fills or burns inside of a body, as many small masses.

    How it moves is up to you, in a component of your own. This adds it up, so that it can go into
    an Inertia.

    The motion is that component, and these are its States:

        masses              in each element, or of one by itself
        velocities          of what is in each element, in body axes and compared to the body. Leave
                            it out, and what goes from one element to another is taken to move
                            together as one. Give it for anything that swirls.

    The container is what it is in, which has the elements. Something that is not in one, such as a
    weight that slides, needs these from the motion too:

        positions           of each mass, in the body frame
        inertias_per_mass   of each one about its own center, in body axes. Leave it out, and each
                            one is a point.

    The masses and the positions can both change during a run. They have to change smoothly.

    The mass, center of gravity and inertia are for all of it together. The first moment rate and
    the internal angular momentum come from how it moves inside, and are about the body origin."""

    def __init__(
        self,
        name: str,
        network: Network,
        motion: Component,
        container: Component = None,
        mass: State = None,
        center_of_gravity: StateArray[3] = None,
        inertia: StateArray[3, 3] = None,
        first_moment_rate: State = None,
        internal_angular_momentum: State = None,
    ):
        self.setup()

    def evaluate_states(self):

        if isinstance(self.container, Component):
            elements = self.container.elements
            inertias_per_mass = self.container.element_inertia_per_mass.value
        else:
            elements = self.motion.positions
            inertias_per_mass = self.motion.inertias_per_mass.value if hasattr(self.motion, "inertias_per_mass") else 0.0

        masses = np.asarray(self.motion.masses.value, dtype=float).reshape(-1)
        positions = np.asarray(elements.value, dtype=float).reshape(-1, 3)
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
            + (masses[:, None, None] * inertias_per_mass).sum(axis=0)
        )

        # Mass that comes and goes in each element, and elements that move
        rates = np.asarray(self.motion.masses.derivative.value, dtype=float).reshape(-1)
        momenta = masses[:, None] * np.asarray(elements.derivative.value, dtype=float).reshape(-1, 3)

        self.first_moment_rate.value = rates @ positions + momenta.sum(axis=0)

        if hasattr(self.motion, "velocities"):
            self.internal_angular_momentum.value = np.cross(positions, masses[:, None] * self.motion.velocities.value).sum(axis=0)
        else:
            self.internal_angular_momentum.value = (
                np.cross(center_of_gravity, rates @ offsets)
                + np.cross(positions, momenta).sum(axis=0)
            )
