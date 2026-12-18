from zlib import crc32

import numpy as np
from fullflow import State


class Sampler:
    """Draw independent samples relative to each State's nominal value."""

    def __init__(self, model, dispersions, seed):
        self.dispersions = dispersions
        self.seed = seed
        self.nominal = {}

        targets = set()
        for name in dispersions:
            target = getattr(model, name, None)
            if not isinstance(target, State) or target.is_derived or not target.is_assigned:
                raise ValueError(f"{name} must be a writable, initialized State in Vehicle.py")
            if id(target) in targets:
                raise ValueError(f"Duplicate dispersion target: {name}")
            targets.add(id(target))

            value = target.value
            if np.ndim(value) or not np.isfinite(value):
                raise ValueError(f"{name} must have a finite scalar nominal value")
            self.nominal[name] = value

    def _draw(self, name, n):
        """Use a stable stream for each name, independent of configuration order."""

        method, distribution, *parameters = self.dispersions[name]
        rng = np.random.default_rng([self.seed, crc32(name.encode())])
        values = getattr(rng, distribution)(*parameters, size=n)

        if method == "offset":
            values = self.nominal[name] + values
        elif method == "factor":
            values = self.nominal[name] * values
        elif method != "absolute":
            raise ValueError(f"Unknown dispersion method for {name}: {method}")

        if np.shape(values) != (n,) or not np.all(np.isfinite(values)):
            raise ValueError(f"Expected one finite scalar per sample for {name}")
        return values

    def sample(self, n):
        """Prepare all draws and iterate over the nominal case followed by n flights."""

        columns = {name: self._draw(name, n) for name in self.dispersions}
        return self._cases(columns, n)

    def _cases(self, columns, n):
        yield 0, self.nominal.copy()
        for i in range(n):
            yield i + 1, {name: float(values[i]) for name, values in columns.items()}
