import numpy as np
from fullflow import (
    Balance,
    Sequence,
    State,
)


def release_support(t, axial_reaction, active):
    return 0.0 if active and axial_reaction < 0.0 else active


def rail_exit(t, distance, length, ground_support, active):
    return 0.0 if active and not ground_support and distance >= length else active


def rail_constraints(
    name,
    network,
    position,
    origin,
    direction,
    length,
    ground_support,
    rail_active,
    mass,
    first_moment,
    linear_momentum,
    linear_rate,
    angular_rate,
    ports,
    reaction_force,
    reaction_moment,
):
    def internal_momentum():
        momentum = first_moment.derivative.value.copy()
        for flow, position, *_ in ports:
            r = position.value if hasattr(position, "value") else position
            momentum += float(flow.value) * np.asarray(r)
        return momentum

    J = State()
    J <<= internal_momentum
    J_rate = J.derivative

    def rail_angular_momentum():
        speed = (linear_momentum[2].value - J.value[2]) / mass.value
        return np.cross(first_moment.value, np.array([0.0, 0.0, speed]))

    H_rail = State()
    H_rail <<= rail_angular_momentum
    H_rail_rate = H_rail.derivative

    def force_balance(i):
        if ground_support.value or (rail_active.value and i != 2):
            return linear_rate[i].value - J_rate.value[i]
        return reaction_force[i].value

    def moment_balance(i):
        if ground_support.value:
            return angular_rate[i].value
        if rail_active.value:
            return angular_rate[i].value - H_rail_rate.value[i]
        return reaction_moment[i].value

    for i in range(3):
        Balance(
            f"{name} Force {i}",
            network,
            variable=reaction_force[i],
            function=lambda i=i: force_balance(i),
        )
        Balance(
            f"{name} Moment {i}",
            network,
            variable=reaction_moment[i],
            function=lambda i=i: moment_balance(i),
        )

    distance = State()
    distance <<= lambda: float((position.value - origin) @ direction)

    Sequence(
        f"{name} Ground Support Release",
        network,
        target=ground_support,
        function=release_support,
        inputs=[reaction_force[2], ground_support],
        event=True,
    )

    Sequence(
        f"{name} Exit",
        network,
        target=rail_active,
        function=rail_exit,
        inputs=[distance, length, ground_support, rail_active],
        event=True,
    )
