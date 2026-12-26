"""The momentum of a Body, and how the forces on it change it.

m, c and I are the mass, center of gravity and inertia. J and K are the momentum and angular
momentum of the mass that moves inside the body or on its way out, in body axes."""

import numpy as np

from .Frames import quaternion_to_matrix


# ---- Mass That Moves Inside ---- #
def internal_momentum(body):

    J = body.inertia.first_moment_rate.value

    for item in body.forces:
        J = J + item.mass_flow.value * item.exit_position()

    K = body.inertia.internal_angular_momentum.value - np.cross(body.inertia.center_of_gravity.value, J)

    return J, K


def center_of_gravity_rate(body):
    """How fast the center of gravity moves along the body."""

    rate = body.inertia.first_moment_rate.value

    for item in body.forces:
        rate = rate + item.mass_flow.value * body.inertia.center_of_gravity.value

    return rate / body.inertia.mass.value


# ---- Momentum ---- #
def momentum_from(body, velocity, attitude, omega):
    """Momentum, and angular momentum about the center of gravity, in launch axes."""

    m = body.inertia.mass.value
    c = body.inertia.center_of_gravity.value
    I = body.inertia.inertia.value
    J, K = internal_momentum(body)
    R = quaternion_to_matrix(attitude)

    return np.concatenate((
        m * (velocity + R @ np.cross(omega, c)) + R @ J,
        R @ (I @ omega + K),
    ))


def momentum_inside(body):
    """The part of both that is from mass that moves inside, in launch axes."""

    J, K = internal_momentum(body)
    R = body.body_to_launch.value

    return np.concatenate((R @ J, R @ K))


def joined_motion(bodies):
    """Position, velocity, attitude and angular velocity of several bodies, if they locked together now.

    They line up with the attitude of the first one, and keep their total momentum and angular
    momentum. One body by itself keeps the motion it has."""

    first = bodies[0]

    if len(bodies) == 1:
        return first.position.value, first.velocity.value, first.attitude.value, first.angular_velocity.value

    # All of them together: c and I are in body axes, and the rest is in launch axes
    m = 0.0
    c = np.zeros(3)
    position = np.zeros(3)      # of the center of gravity
    momentum = np.zeros(3)

    for body in bodies:
        mass = body.inertia.mass.value
        m = m + mass
        c = c + mass * body.inertia.center_of_gravity.value
        position = position + mass * body.center_of_gravity_position.value
        momentum = momentum + mass * center_of_gravity_velocity(body)

    c = c / m
    position = position / m
    velocity = momentum / m

    I = np.zeros((3, 3))
    angular_momentum = np.zeros(3)

    for body in bodies:
        mass = body.inertia.mass.value
        offset = body.inertia.center_of_gravity.value - c
        I = I + body.inertia.inertia.value + mass * (offset @ offset * np.eye(3) - np.outer(offset, offset))

        spin = body.body_to_launch.value @ body.inertia.inertia.value @ body.angular_velocity.value
        arm = body.center_of_gravity_position.value - position
        angular_momentum = angular_momentum + spin + np.cross(arm, mass * center_of_gravity_velocity(body))

    R = first.body_to_launch.value
    omega = np.linalg.solve(I, R.T @ angular_momentum)

    return position - R @ c, velocity - R @ np.cross(omega, c), first.attitude.value, omega


def center_of_gravity_velocity(body):
    """In launch axes, without what comes from mass that moves inside."""

    omega = body.angular_velocity.value

    return body.velocity.value + body.body_to_launch.value @ np.cross(omega, body.inertia.center_of_gravity.value)


def momentum_rate(body):
    """How fast the momentum changes because of the forces, in launch axes."""

    c = body.inertia.center_of_gravity.value
    c_rate = center_of_gravity_rate(body)

    v = body.velocity_body.value
    omega = body.angular_velocity.value

    force = np.zeros(3)
    moment = np.zeros(3)        # about the center of gravity

    for item in body.forces:

        force = force + item.total_force.value
        moment = moment + item.total_moment.value - np.cross(c, item.total_force.value)

        # Mass that leaves takes its momentum with it
        mass_flow = item.mass_flow.value
        r = item.exit_position()

        force = force - mass_flow * (v + np.cross(omega, r))
        moment = moment - mass_flow * np.cross(r - c, np.cross(omega, r - c) - c_rate)

    R = body.body_to_launch.value

    return np.concatenate((R @ force, R @ moment))
