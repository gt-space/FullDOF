from abc import ABC, abstractmethod
from copy import deepcopy

import numpy as np
from fullflow import State, StateArray


class Distribution(ABC):
    """Base class for sampling random values."""

    @abstractmethod
    def sample(self, rng):
        pass


class Normal(Distribution):
    """Sample normally distributed values with a mean and standard deviation."""

    def __init__(self, mean, std):
        self.mean = np.array(mean, dtype=float)
        self.std = np.array(std, dtype=float)
        if not np.all(np.isfinite(self.mean)) or not np.all(np.isfinite(self.std)):
            raise ValueError("Normal parameters must be finite.")
        if np.any(self.std < 0):
            raise ValueError("Standard deviation must be nonnegative.")
        np.broadcast_arrays(self.mean, self.std)

    def sample(self, rng):
        return rng.normal(self.mean, self.std)


class Uniform(Distribution):
    """Sample uniformly between a lower and upper bound."""

    def __init__(self, low, high):
        self.low = np.array(low, dtype=float)
        self.high = np.array(high, dtype=float)
        if not np.all(np.isfinite(self.low)) or not np.all(np.isfinite(self.high)):
            raise ValueError("Uniform parameters must be finite.")
        if np.any(self.low > self.high):
            raise ValueError("Uniform lower bound cannot exceed its upper bound.")

    def sample(self, rng):
        return rng.uniform(self.low, self.high)


class Choice(Distribution):
    """Sample one of several discrete values with optional probabilities."""

    def __init__(self, values, probabilities=None):
        self.values = deepcopy(tuple(values))
        if not self.values:
            raise ValueError("Choice requires at least one value.")
        self.probabilities = None
        if probabilities is not None:
            p = np.array(probabilities, dtype=float)
            if (p.shape != (len(self.values),) or not np.all(np.isfinite(p))
                    or np.any(p < 0) or not np.isclose(p.sum(), 1, rtol=0, atol=1e-8)):
                raise ValueError("Choice probabilities must match the values and sum to one.")
            self.probabilities = p / p.sum()

    def sample(self, rng):
        index = rng.choice(len(self.values), p=self.probabilities)
        return deepcopy(self.values[index])


class Perturbation(ABC):
    """Apply a sampled value to a State or StateArray relative to its nominal value."""

    def __init__(self, target, distribution, bounds=None):
        if not isinstance(target, (State, StateArray)):
            raise TypeError("Perturbation targets must be States or StateArrays.")
        if target.is_derived or not target.is_assigned:
            raise ValueError("Perturbation targets must be assigned, writable States.")
        if not isinstance(distribution, Distribution):
            raise TypeError("Expected a Distribution.")

        self.target = target
        self.distribution = distribution
        self._nominal = deepcopy(target.value)
        self.bounds = bounds
        if bounds is not None:
            low, high = bounds
            if low is not None and high is not None and low > high:
                raise ValueError("Lower bound cannot exceed upper bound.")
            if any(limit is not None and np.isnan(limit) for limit in bounds):
                raise ValueError("Bounds cannot be NaN.")

    @property
    def nominal(self):
        return deepcopy(self._nominal)

    def sample(self, rng):
        return self.distribution.sample(rng)

    def _numeric_nominal(self):
        nominal = np.asarray(self._nominal)
        if nominal.dtype.kind not in "biuf":
            raise TypeError("Factors and offsets require numeric targets.")
        return nominal

    @abstractmethod
    def _transform(self, sample):
        pass

    def apply(self, sample):
        """Apply a raw sample to the original nominal value, not the current value."""
        if self.target.is_derived or not self.target.is_assigned:
            raise ValueError("Perturbation targets must be assigned, writable States.")

        value = np.asarray(self._transform(sample))
        nominal = np.asarray(self._nominal)
        if value.shape != nominal.shape:
            raise ValueError(f"Expected shape {nominal.shape}; got {value.shape}.")

        if nominal.dtype.kind in "biuf":
            if value.dtype.kind not in "biuf":
                raise TypeError("Numeric targets require numeric samples.")
            if not np.all(np.isfinite(value)):
                raise ValueError("Perturbed values must be finite.")
            if self.bounds is not None:
                low, high = self.bounds
                if ((low is not None and np.any(value < low))
                        or (high is not None and np.any(value > high))):
                    raise ValueError("Perturbed value is outside its bounds.")
        elif self.bounds is not None:
            raise TypeError("Numeric bounds require a numeric target.")

        self.target.value = value.item() if value.ndim == 0 else value.copy()
        return deepcopy(self.target.value)


class Factor(Perturbation):
    """Multiply the nominal value by a sampled factor."""

    def _transform(self, sample):
        return self._numeric_nominal() * sample


class Offset(Perturbation):
    """Add a sampled offset to the nominal value."""

    def _transform(self, sample):
        return self._numeric_nominal() + sample


class Absolute(Perturbation):
    """Replace the nominal value with a sampled value."""

    def _transform(self, sample):
        return sample
