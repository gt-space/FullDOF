import numpy as np

from .Frames import cross


# Everything here is in body axes, and measured from the reference point.
#
#   m       mass
#   h       first moment: mass times how far the center of gravity is from the reference point
#   I       inertia about the reference point
#   J, K    momentum and angular momentum of what moves inside the body or on its way out
#   P, H    momentum and angular momentum of all of it


# ---- Momentum ---- #
def momentum(m, h, I, J, K, v, omega):

    P = m * v + cross(omega, h) + J
    H = I @ omega + cross(h, v) + K

    return P, H


# ---- Velocity From the Momentum ---- #
def velocity(m, h, I, J, K, P, H):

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

    return v, omega


# ---- Momentum Rate ---- #
def momentum_rate(F, M, P, H, v, omega, ports):

    # Mass that leaves takes its momentum with it
    linear_flux = np.zeros(3)
    angular_flux = np.zeros(3)

    for flow, r, u in ports:

        outlet_velocity = v + cross(omega, r) + u

        linear_flux = linear_flux + flow * outlet_velocity
        angular_flux = angular_flux + flow * cross(r, outlet_velocity)

    linear_rate = F - cross(omega, P) - linear_flux
    angular_rate = M - cross(omega, H) - cross(v, P) - angular_flux

    return linear_rate, angular_rate
