"""Turning a Part by its angles about the body x, y and z axes."""

import numpy as np


def cross_matrix(vector):
    """cross_matrix(a) @ b is the cross product of a and b."""

    x, y, z = vector

    return np.array([
        [0.0, -z, y],
        [z, 0.0, -x],
        [-y, x, 0.0],
    ])


def rotation_to_matrix(rotation):
    """Matrix that turns a vector by the angles about x, y and z [rad]."""

    angle = np.sqrt(rotation @ rotation)
    K = cross_matrix(rotation)

    if angle < 1e-6:
        return np.eye(3) + K

    return np.eye(3) + np.sin(angle) / angle * K + (1.0 - np.cos(angle)) / angle**2 * K @ K


def rotation_to_angular_velocity(rotation, rotation_rate):
    """Angular velocity of something whose rotation is changing [rad/s]."""

    angle = np.sqrt(rotation @ rotation)
    K = cross_matrix(rotation)

    if angle < 1e-3:
        return rotation_rate + 0.5 * K @ rotation_rate

    return (
        np.eye(3)
        + (1.0 - np.cos(angle)) / angle**2 * K
        + (angle - np.sin(angle)) / angle**3 * K @ K
    ) @ rotation_rate
