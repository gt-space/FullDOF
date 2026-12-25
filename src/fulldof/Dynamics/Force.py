import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)


class Force(Component):
    """A force on a Body, and where it acts.

    body            the Body it acts on
    force           in body axes [N]
    position        where it acts, in the body frame [m]
    moment          any extra twist, in body axes [N m]. The one from the force acting away from
                    the center of gravity is added by the Body.
    mass_flow       mass that leaves the body there [kg/s], or below zero for mass that comes in

    The force and position are three numbers each, or one row of three for every point of a force
    that is spread out. Use one State that holds an array when there are many points.

    The mass flow only takes away the momentum that the mass had from moving along with the body.
    Any push from how it leaves is part of the force."""

    def __init__(
        self,
        name: str,
        network: Network,
        body: Component,
        force: State,
        position: State = (0.0, 0.0, 0.0),
        moment: StateArray[3] = (0.0, 0.0, 0.0),
        mass_flow: State = 0.0,
        total_force: StateArray[3] = None,
        total_moment: StateArray[3] = None,
    ):
        self.setup()
        self.body.forces.append(self)

    def evaluate_states(self):

        force = np.asarray(self.force.value, dtype=float).reshape(-1, 3)
        position = np.asarray(self.position.value, dtype=float).reshape(-1, 3)

        if len(force) != len(position):
            raise ValueError(f"{self.name} has {len(force)} forces and {len(position)} positions")

        if len(position) > 1 and self.mass_flow.value != 0.0:
            raise ValueError(f"{self.name} needs one position for its mass flow")

        self.total_force.value = force.sum(axis=0)
        self.total_moment.value = self.moment.value + np.cross(position, force).sum(axis=0)     # about the origin


    def exit_position(self):
        """Where the mass flow leaves."""
        return np.asarray(self.position.value, dtype=float).reshape(-1, 3)[0]
