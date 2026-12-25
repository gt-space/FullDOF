from zlib import crc32

import numpy as np
from fullflow import State


class Sampler:
    """Draws new values for the States in a table of perturbations, and puts them in.

    Every State gets a draw of its own, and so does every number in a State that holds an array."""

    def __init__(self, perturbations, seed):

        self.perturbations = perturbations
        self.seed = seed
        self.states = {name: states_in(line[0]) for name, line in perturbations.items()}

        self._check()
        self.nominal = {name: [state.value for state in states] for name, states in self.states.items()}


    def sample(self, flight):
        """Values for one flight. They only depend on the seed, the name and the number of the flight."""

        if flight == 0:
            return self.nominal

        return {name: self._draw(name, flight) for name in self.perturbations}


    def apply(self, values):

        for name, states in self.states.items():
            for state, value in zip(states, values[name]):
                state.value = value


    def _draw(self, name, flight):

        _, method, *distribution = self.perturbations[name]
        nominal = self.nominal[name]
        random = np.random.default_rng([self.seed, crc32(name.encode()), flight])

        if method == "choice":
            options, = distribution
            return [options[i] for i in random.integers(len(options), size=len(nominal))]

        kind, *numbers = distribution
        sizes = [np.size(value) for value in nominal]
        draws = np.split(getattr(random, kind)(*numbers, size=sum(sizes)), np.cumsum(sizes)[:-1])

        return [combine(method, value, draw) for value, draw in zip(nominal, draws)]


    def _check(self):

        owners = {}

        for name, states in self.states.items():

            method = self.perturbations[name][1]

            if method not in ("factor", "offset", "absolute", "choice"):
                raise ValueError(f"{name}: {method!r} is not one of factor, offset, absolute or choice")

            for state in states:
                if state.is_derived or not state.is_assigned:
                    raise ValueError(f"{name}: every State needs a value of its own, and not one that is worked out from others")
                if id(state) in owners:
                    raise ValueError(f"{owners[id(state)]} and {name} both change the same State")
                owners[id(state)] = name


# ---- A New Value, From the Nominal One and a Draw ---- #
def combine(method, nominal, draw):

    draw = draw.reshape(np.shape(nominal))

    if method == "factor":
        draw = nominal * draw
    elif method == "offset":
        draw = nominal + draw

    return draw if np.ndim(nominal) else draw.item()


# ---- Every State in a State, a StateArray, or a List of Either ---- #
def states_in(target):

    if isinstance(target, State):
        return [target]

    return [state for item in target for state in states_in(item)]
