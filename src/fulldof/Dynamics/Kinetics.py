import numpy as np

from .Frames import quaternion_to_matrix


class Kinetics:
    """The momentum of a Body, and the loads that change it.

    m, c and I are the mass, center of gravity and inertia. J and K are the momentum and angular
    momentum of the mass that moves inside the body or on its way out, in body axes."""

    # ---- Mass That Moves Inside ---- #
    def internal_momentum(self):

        J = self.inertia.first_moment_rate.value

        for load in self.loads:
            J = J + load.mass_flow.value * load.exit_position()

        K = self.inertia.internal_angular_momentum.value - np.cross(self.inertia.center_of_gravity.value, J)

        return J, K


    def center_of_gravity_rate(self):
        """How fast the center of gravity moves along the body [m/s]."""

        rate = self.inertia.first_moment_rate.value

        for load in self.loads:
            rate = rate + load.mass_flow.value * self.inertia.center_of_gravity.value

        return rate / self.inertia.mass.value


    # ---- Momentum ---- #
    def momentum_from(self, velocity, attitude, omega):
        """Momentum, and angular momentum about the center of gravity, in launch axes."""

        m = self.inertia.mass.value
        c = self.inertia.center_of_gravity.value
        I = self.inertia.inertia.value
        J, K = self.internal_momentum()
        R = quaternion_to_matrix(attitude)

        return np.concatenate((
            m * (velocity + R @ np.cross(omega, c)) + R @ J,
            R @ (I @ omega + K),
        ))


    def momentum_rate(self):
        """Forces, and moments about the center of gravity, in launch axes."""

        m = self.inertia.mass.value
        c = self.inertia.center_of_gravity.value
        I = self.inertia.inertia.value
        J, _ = self.internal_momentum()
        c_rate = self.center_of_gravity_rate()

        R = self.body_to_launch.value
        v = self.velocity_body.value
        omega = self.angular_velocity.value

        # Gravity and Coriolis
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

        return np.concatenate((R @ force, R @ moment))
