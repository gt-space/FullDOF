import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)

from .Frames import cross
from .Kinematics import Kinematics
from .Kinetics import momentum, momentum_rate, velocity


class Body(Component):
    """Something that flies, such as a whole vehicle or one stage of it.

    inertia     the Inertia with everything that is on it
    forces      list of (force, position)
    moments     list of moments that are not from a force in the list
    ports       where mass leaves: list of (mass flow, position), or (mass flow, position, velocity)
                if the port itself moves along the body
    free        1 when it flies by itself, 0 when it is held
    rides_on    the Body that it moves along with until it is free. Without one, it stays where it is,
                such as on the pad.

    Positions on the body are in the body frame, and forces, moments, velocities and momentums are in
    body axes. The dynamics are about the reference point of the Inertia:

    position            of the reference point, in launch axes
    quaternion          from body axes to launch axes, scalar first
    rotation            matrix from body axes to launch axes
    velocity            of the reference point
    angular_velocity    [rad/s]

    It starts from the values that the position, quaternion, velocity and angular velocity have at the
    start of the run. A body that rides on another one gets them from that one."""

    def __init__(
        self,
        name: str,
        network: Network,
        inertia: Component,
        forces: list,
        moments: list = (),
        ports: list = (),
        free: State = 1.0,
        rides_on: Component = None,
        position: StateArray[3] = (0.0, 0.0, 0.0),
        quaternion: StateArray[4] = (1.0, 0.0, 0.0, 0.0),
        velocity: StateArray[3] = (0.0, 0.0, 0.0),
        angular_velocity: StateArray[3] = (0.0, 0.0, 0.0),
        rotation: StateArray[3, 3] = None,
        linear_momentum: StateArray[3] = None,
        angular_momentum: StateArray[3] = None,
        change: StateArray[6] = np.zeros(6),
    ):
        self.setup()

        # The position and attitude are a component of their own. The air pressure depends on them, and
        # the mass that leaves often depends on the air pressure. Here, that would be a loop.
        self.kinematics = Kinematics(f"{name} Kinematics", network, body=self)

    @property
    def ignored_export_attributes(self):
        return {"forces", "moments", "ports", "change"}

    def evaluate_states(self):

        if self.flying:
            self.fly()
        else:
            self.ride()

    @property
    def flying(self):
        """Free, and past the very start, where it has the position and velocity that it was given."""

        return self.free.value > 0.5 and self.network.time.value > 0.0

    def fly(self):
        """Move with its own momentum."""

        # Only the change is integrated, so that it carries on from wherever it was let go
        change = self.change.value - self.change.previous

        self.linear_momentum.value = self.linear_momentum.previous + change[0:3]
        self.angular_momentum.value = self.angular_momentum.previous + change[3:6]

        self.velocity.value, self.angular_velocity.value = velocity(
            *self.mass_properties(),
            self.linear_momentum.value,
            self.angular_momentum.value,
        )

    def ride(self):
        """Move along with the body that it is on, or stay still."""

        carrier = self.rides_on

        if isinstance(carrier, Component):

            r = self.inertia.reference_point.value - carrier.inertia.reference_point.value

            self.angular_velocity.value = carrier.angular_velocity.value
            self.velocity.value = carrier.velocity.value + cross(carrier.angular_velocity.value, r)

        self.linear_momentum.value, self.angular_momentum.value = momentum(
            *self.mass_properties(),
            self.velocity.value,
            self.angular_velocity.value,
        )

    def mass_properties(self):
        """Mass, first moment and inertia, and the momentum of what moves inside or on its way out."""

        J = self.inertia.first_moment.derivative.value

        for flow, position, *moving in self.ports.value:
            J = J + flow.value * self.arm(position)

        return (
            self.inertia.mass.value,
            self.inertia.first_moment.value,
            self.inertia.inertia_about_reference.value,
            J,
            self.inertia.internal_angular_momentum.value,
        )

    def arm(self, position):
        """How far a position on the body is from the reference point."""

        return numbers(position) - self.inertia.reference_point.value

    @property
    def dynamics(self):

        rate = np.zeros(6)

        if self.free.value > 0.5:

            v = self.velocity.value
            omega = self.angular_velocity.value

            F = np.zeros(3)
            M = np.zeros(3)

            for force, position in self.forces.value:
                F = F + numbers(force)
                M = M + cross(self.arm(position), numbers(force))

            for moment in self.moments.value:
                M = M + numbers(moment)

            ports = [
                (flow.value, self.arm(position), numbers(moving[0]) if moving else np.zeros(3))
                for flow, position, *moving in self.ports.value
            ]

            rate[0:3], rate[3:6] = momentum_rate(
                F, M, self.linear_momentum.value, self.angular_momentum.value, v, omega, ports
            )

        return [(self.change[i], rate[i]) for i in range(6)]


# ---- Something That Is Given as States or as Plain Numbers ---- #
def numbers(value):
    return np.asarray(value.value if hasattr(value, "value") else value, dtype=float)
