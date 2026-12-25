from zlib import crc32

import numpy as np
from fullflow import State


class Perturbation:
    """One line of the table: the States it changes, and how to draw new values for them.

    Every State in it gets a draw of its own, and so does every number in a State that holds an array."""

    def __init__(self, name, target, method, *distribution):

        self.name = name
        self.method = method
        self.distribution = distribution
        self.states = states_in(target)

        if method not in ("factor", "offset", "absolute", "choice"):
            raise ValueError(f"{name}: {method!r} is not one of factor, offset, absolute or choice")

        for state in self.states:
            if state.is_derived or not state.is_assigned:
                raise ValueError(f"{name}: every State needs a value of its own, and not one that is worked out from others")

        self.nominal = [state.value for state in self.states]


    def draw(self, seed, flight):
        """A value for each State. It only depends on the seed, the name and the number of the flight."""

        if flight == 0:
            return self.nominal

        random = np.random.default_rng([seed, crc32(self.name.encode()), flight])

        if self.method == "choice":
            options, = self.distribution
            return [options[i] for i in random.integers(len(options), size=len(self.states))]

        distribution, *numbers = self.distribution
        sizes = [np.size(value) for value in self.nominal]
        drawn = np.split(getattr(random, distribution)(*numbers, size=sum(sizes)), np.cumsum(sizes)[:-1])

        return [self._apply(nominal, change) for nominal, change in zip(self.nominal, drawn)]


    def set(self, values):

        for state, value in zip(self.states, values):
            state.value = value


    def _apply(self, nominal, change):

        change = change.reshape(np.shape(nominal))

        if self.method == "factor":
            change = nominal * change
        elif self.method == "offset":
            change = nominal + change

        return change if np.ndim(nominal) else change.item()


# ---- Every State in a State, a StateArray, or a List of Either ---- #
def states_in(target):

    if isinstance(target, State):
        return [target]

    return [state for item in target for state in states_in(item)]
