from fullflow import State, StateArray


def vector(value=None):
    """A StateArray from anything with three values, so that each one can be used by itself.

    With no value it is three empty States, for a result to go into. FullFlow should do this by
    itself for every input that is a StateArray. When it does, this can be removed."""

    if isinstance(value, StateArray):
        return value

    if value is None:
        return StateArray([State() for _ in range(3)])

    return StateArray([v if isinstance(v, State) else State(float(v)) for v in value])
