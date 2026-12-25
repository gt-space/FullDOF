import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)


class Freestream(Component):
    """The air that a body flies through.

    The density, speed of sound and wind are the ones where the body is. The wind is in launch axes,
    and is the way that the air moves: a wind of (5, 0, 0) blows toward the east.

    velocity                of the center of gravity through the air, in body axes
    airspeed
    mach_number
    dynamic_pressure

    The angles are in radians, for a body with its nose along its x axis:

    angle_of_attack         in the x-z plane of the body
    sideslip_angle          out of that plane
    total_angle_of_attack   between the nose and the way it flies"""

    def __init__(
        self,
        name: str,
        network: Network,
        body: Component,
        density: State,
        speed_of_sound: State,
        wind: StateArray[3] = (0.0, 0.0, 0.0),
        velocity: StateArray[3] = None,
        airspeed: State = None,
        mach_number: State = None,
        dynamic_pressure: State = None,
        angle_of_attack: State = None,
        sideslip_angle: State = None,
        total_angle_of_attack: State = None,
    ):
        self.setup()

    def evaluate_states(self):

        body = self.body
        center_of_gravity = body.inertia.center_of_gravity.value

        velocity = (
            body.velocity_body.value
            + np.cross(body.angular_velocity.value, center_of_gravity)
            - body.body_to_launch.value.T @ self.wind.value
        )
        airspeed = np.sqrt(velocity @ velocity)
        x, y, z = velocity

        self.velocity.value = velocity
        self.airspeed.value = airspeed
        self.mach_number.value = airspeed / self.speed_of_sound.value
        self.dynamic_pressure.value = 0.5 * self.density.value * airspeed**2

        self.angle_of_attack.value = np.arctan2(z, x)
        self.sideslip_angle.value = np.arctan2(y, np.sqrt(x * x + z * z))
        self.total_angle_of_attack.value = np.arctan2(np.sqrt(y * y + z * z), x)


    def velocities_at(self, positions):
        """Of points on the body through the air, in body axes. They differ when it turns."""

        offsets = positions - self.body.inertia.center_of_gravity.value

        return self.velocity.value + np.cross(self.body.angular_velocity.value, offsets)
