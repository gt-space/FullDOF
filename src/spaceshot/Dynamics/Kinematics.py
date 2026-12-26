import numpy as np
from fullflow import (
    Component,
    Network,
    StateArray,
)

from .Frames import quaternion_to_rotation_matrix


class Kinematics(Component):
    """Position and attitude of a Body. The Body makes this one itself."""

    def __init__(
        self,
        name: str,
        network: Network,
        body: Component,
        change: StateArray[7] = np.zeros(7),
    ):
        self.setup()

    @property
    def ignored_export_attributes(self):
        return {"change"}

    def evaluate_states(self):

        body = self.body
        carrier = body.rides_on

        if body.flying:

            # Only the change is integrated, so that it carries on from wherever it was let go
            change = self.change.value - self.change.previous

            body.position.value = body.position.previous + change[0:3]
            body.quaternion.value = body.quaternion.previous + change[3:7]

        elif isinstance(carrier, Component):

            r = body.inertia.reference_point.value - carrier.inertia.reference_point.value

            body.position.value = carrier.position.value + carrier.rotation.value @ r
            body.quaternion.value = carrier.quaternion.value

        body.rotation.value = quaternion_to_rotation_matrix(body.quaternion.value)

    @property
    def dynamics(self):

        body = self.body
        rate = np.zeros(7)

        if body.free.value > 0.5:
            rate[0:3] = body.rotation.value @ body.velocity.value
            rate[3:7] = quaternion_rate(body.quaternion.value, body.angular_velocity.value)

        return [(self.change[i], rate[i]) for i in range(7)]


# ---- Quaternion Rate ---- #
def quaternion_rate(quaternion, angular_velocity):
    """How fast the quaternion from body axes to launch axes changes."""

    q0, q1, q2, q3 = quaternion
    wx, wy, wz = angular_velocity

    return 0.5 * np.array([
        -q1*wx - q2*wy - q3*wz,
         q0*wx + q2*wz - q3*wy,
         q0*wy + q3*wx - q1*wz,
         q0*wz + q1*wy - q2*wx,
    ])
