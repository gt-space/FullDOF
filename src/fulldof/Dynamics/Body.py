import numpy as np
from fullflow import (
    Component,
    Network,
    State,
    StateArray,
)

from .Frames import quaternion_rate, quaternion_to_matrix


class Body(Component):
    """One rigid object that moves because of its loads.

    inertia             an Inertia or a Layout
    loads               a list of Load

    Where it is and how it moves. What you give these is how the flight starts:

    position            of the nose tip, in the launch frame [m]
    velocity            of the nose tip, in the launch frame [m/s]
    attitude            quaternion from body axes to launch axes, scalar first. It points straight
                        up if you leave it out.
    angular_velocity    in body axes [rad/s]

    What it flies in. The launch frame is fixed to the ground, with z up:

    gravity             in the launch frame [m/s^2]. For an Earth that turns, include the
                        centrifugal part.
    earth_rate          how fast the launch frame turns, in the launch frame [rad/s]
    flying              0 holds it still, such as on the launch pad

    For loads and plots:

    velocity_body               in body axes [m/s]
    body_to_launch              matrix from body axes to launch axes
    center_of_gravity_position  in the launch frame [m]

    The acceleration of the nose tip is velocity.derivative."""

    def __init__(
        self,
        name: str,
        network: Network,
        inertia: Component,
        loads: list[Component],
        position: StateArray[3] = (0.0, 0.0, 0.0),
        velocity: StateArray[3] = (0.0, 0.0, 0.0),
        attitude: StateArray[4] = (0.5**0.5, 0.0, -(0.5**0.5), 0.0),
        angular_velocity: StateArray[3] = (0.0, 0.0, 0.0),
        gravity: StateArray[3] = (0.0, 0.0, -9.80665),
        earth_rate: StateArray[3] = (0.0, 0.0, 0.0),
        flying: State = 1.0,
        velocity_body: StateArray[3] = None,
        body_to_launch: StateArray[3, 3] = None,
        center_of_gravity_position: StateArray[3] = None,
        riding: State = 0.0,
        ride: State = None,
        stopped: State = 0.0,
        momentum: StateArray[13] = (1.0,) * 13,
        momentum_offset: StateArray[13] = (0.0,) * 13,
    ):
        self.setup()

    @property
    def ignored_export_attributes(self):
        return {"riding", "ride", "stopped", "momentum", "momentum_offset"}


    # ---- Where It Is ---- #
    def evaluate_states(self):

        R = quaternion_to_matrix(self.attitude.value)

        self.body_to_launch.value = R
        self.velocity_body.value = R.T @ self.velocity.value
        self.center_of_gravity_position.value = self.position.value + R @ self.inertia.center_of_gravity.value

        # The offset stays the same in flight. While something else sets the motion, the offset is what
        # makes the solver give that motion, so nothing jumps when the body is let go.
        if self.riding.value > 0.5:
            ride = self.ride.value
            offset = self.momentum_from(ride[0:3], ride[3:6], ride[6:10], ride[10:13]) - self.momentum.previous

        elif self.flying.value * (1.0 - self.stopped.value) < 0.5:
            offset = self.momentum_from(
                self.position.previous,
                self.velocity.previous,
                self.attitude.previous,
                self.angular_velocity.previous,
            ) - self.momentum.previous

        else:
            offset = self.momentum_offset.previous

        self.momentum_offset.value = offset
        self.momentum.value = self.momentum_from(
            self.position.value,
            self.velocity.value,
            self.attitude.value,
            self.angular_velocity.value,
        ) - offset


    def momentum_from(self, position, velocity, attitude, omega):
        """What is integrated: momentum, angular momentum, center of gravity and attitude.

        They are in launch axes. The angular momentum is about the center of gravity."""

        R = quaternion_to_matrix(attitude)
        m, c, I = self.inertia.mass.value, self.inertia.center_of_gravity.value, self.inertia.inertia.value
        J, K, _ = self.internal_motion()

        return np.concatenate((
            m * (velocity + R @ np.cross(omega, c)) + R @ J,
            R @ (I @ omega + K),
            position + R @ c,
            attitude,
        ))


    def internal_motion(self):
        """Momentum and angular momentum of the mass that moves inside, and how fast the center of
        gravity moves along the body. All in body axes."""

        m, c = self.inertia.mass.value, self.inertia.center_of_gravity.value

        J = self.inertia.first_moment_rate.value
        c_rate = J / m

        for load in self.loads:
            mass_flow = load.mass_flow.value
            J = J + mass_flow * load.exit_position()
            c_rate = c_rate + mass_flow * c / m

        K = self.inertia.internal_angular_momentum.value - np.cross(c, J)

        return J, K, c_rate


    # ---- Equations of Motion ---- #
    def momentum_rate(self):
        """How fast what is integrated changes, in launch axes. It is zero while the body is held."""

        m, c, I = self.inertia.mass.value, self.inertia.center_of_gravity.value, self.inertia.inertia.value
        J, _, c_rate = self.internal_motion()

        R = self.body_to_launch.value
        v = self.velocity_body.value
        omega = self.angular_velocity.value

        # Gravity and Coriolis, with the moment about the center of gravity
        P = m * (v + np.cross(omega, c)) + J
        earth_rate = R.T @ self.earth_rate.value

        force = m * R.T @ self.gravity.value - 2.0 * np.cross(earth_rate, P)
        moment = 2.0 * np.cross(I @ earth_rate, omega) - np.trace(I) * np.cross(earth_rate, omega)

        for load in self.loads:

            force = force + load.total_force.value
            moment = moment + load.total_moment.value - np.cross(c, load.total_force.value)

            # Leaving mass takes its momentum with it
            mass_flow = load.mass_flow.value
            r = load.exit_position()

            force = force - mass_flow * (v + np.cross(omega, r))
            moment = moment - mass_flow * np.cross(r - c, np.cross(omega, r - c) - c_rate)

        return self.flying.value * (1.0 - self.riding.value) * (1.0 - self.stopped.value) * np.concatenate((
            R @ force,
            R @ moment,
            R @ (v + np.cross(omega, c) + c_rate),
            quaternion_rate(self.attitude.value, omega),
        ))


    @property
    def dynamics(self):

        rate = self.momentum_rate()

        return (
            [(self.velocity[i], self.momentum[i], rate[i]) for i in range(3)]
            + [(self.angular_velocity[i], self.momentum[i + 3], rate[i + 3]) for i in range(3)]
            + [(self.position[i], self.momentum[i + 6], rate[i + 6]) for i in range(3)]
            + [(self.attitude[i], self.momentum[i + 9], rate[i + 9]) for i in range(4)]
        )
