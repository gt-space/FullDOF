import numpy as np


def constraints(ground_support, rail_active):
    if ground_support:
        return np.ones(6, dtype=bool)
    if rail_active:
        return np.array([True, True, False, True, True, True])
    return np.zeros(6, dtype=bool)


def release_support(t, axial_force, ox_valve, fuel_valve, active):
    if active and ox_valve and fuel_valve and axial_force > 0.0:
        return 0.0
    return active


def rail_exit(t, distance, length, ground_support, active):
    if active and not ground_support and distance >= length:
        return 0.0
    return active
