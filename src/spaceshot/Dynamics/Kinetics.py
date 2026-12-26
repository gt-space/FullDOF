import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)

from .Frames import cross


# Everything here is in body axes, and measured from the reference point. That is a point that stays
# where it is on the body, near the center of gravity, such as the dry center of gravity. Far from it,
# such as at the nose tip, the angular momentum is mostly from the body moving along, and small errors
# in that show up in the rotation.
#
# Ports are where mass leaves. Each one is (mass flow, position), or (mass flow, position, velocity)
# if the port itself moves along the body.


class Velocity(Component):
    """Velocity of the reference point and angular velocity, from the momentum.

    first_moment                    mass times how far the center of gravity is from the reference point
    inertia                         about the reference point
    internal_angular_momentum       of whatever moves inside the body"""

    def __init__(
        self,
        name: str,
        network: Network,
        mass: State,
        first_moment: StateArray[3],
        inertia: StateArray[3, 3],
        linear_momentum: StateArray[3],
        angular_momentum: StateArray[3],
        ports: list,
        internal_angular_momentum: StateArray[3] = (0.0, 0.0, 0.0),
        velocity: StateArray[3] = None,
        angular_velocity: StateArray[3] = None,
    ):
        self.setup()

    @property
    def ignored_export_attributes(self):
        return {"ports"}

    def evaluate_states(self):

        m = self.mass.value
        h = self.first_moment.value
        I = self.inertia.value

        P = self.linear_momentum.value
        H = self.angular_momentum.value

        # Momentum of what moves inside the body or on its way out
        J = self.first_moment.derivative.value
        K = self.internal_angular_momentum.value

        for flow, position, *moving in self.ports.value:
            J = J + flow.value * numbers(position)

        hx = np.array([
            [0.0, -h[2], h[1]],
            [h[2], 0.0, -h[0]],
            [-h[1], h[0], 0.0],
        ])

        A = np.block([
            [m * np.eye(3), -hx],
            [hx, I],
        ])

        v, omega = np.split(np.linalg.solve(A, np.concatenate((P - J, H - K))), 2)

        self.velocity.value = v
        self.angular_velocity.value = omega


class Kinetics(Component):
    """Integrates the momentum, from the forces and moments on the body.

    The momentums need a value to start from, which is zero for a body that is still."""

    def __init__(
        self,
        name: str,
        network: Network,
        linear_momentum: StateArray[3],
        angular_momentum: StateArray[3],
        force: StateArray[3],
        moment: StateArray[3],
        velocity: StateArray[3],
        angular_velocity: StateArray[3],
        ports: list,
        linear_rate: StateArray[3] = None,
        angular_rate: StateArray[3] = None,
    ):
        self.setup()

    @property
    def ignored_export_attributes(self):
        return {"ports"}

    def evaluate_states(self):

        P = self.linear_momentum.value
        H = self.angular_momentum.value
        v = self.velocity.value
        omega = self.angular_velocity.value

        # Mass that leaves takes its momentum with it
        linear_flux = np.zeros(3)
        angular_flux = np.zeros(3)

        for flow, position, *moving in self.ports.value:

            r = numbers(position)
            u = numbers(moving[0]) if moving else np.zeros(3)

            outlet_velocity = v + cross(omega, r) + u

            linear_flux = linear_flux + flow.value * outlet_velocity
            angular_flux = angular_flux + flow.value * cross(r, outlet_velocity)

        self.linear_rate.value = (
            self.force.value
            - cross(omega, P)
            - linear_flux
        )

        self.angular_rate.value = (
            self.moment.value
            - cross(omega, H)
            - cross(v, P)
            - angular_flux
        )

    @property
    def dynamics(self):

        return (
            [(self.linear_momentum[i], self.linear_rate[i]) for i in range(3)]
            + [(self.angular_momentum[i], self.angular_rate[i]) for i in range(3)]
        )


# ---- A Position or Velocity That Is Given as States or as Plain Numbers ---- #
def numbers(value):
    return np.asarray(value.value if hasattr(value, "value") else value, dtype=float)
