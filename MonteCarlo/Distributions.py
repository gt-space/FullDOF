from abc import ABC, abstractmethod
from copy import deepcopy

import numpy as np


class Distribution(ABC):
    """Base class for sampling random values."""

    @abstractmethod
    def sample(self, rng):
        pass


class Normal(Distribution):
    """Sample normally distributed values with a mean and standard deviation."""

    def __init__(self, mean, std):
        self.mean = mean
        self.std = std

    def sample(self, rng):
        return rng.normal(self.mean, self.std)


class Uniform(Distribution):
    """Sample uniformly between a lower and upper bound."""

    def __init__(self, low, high):
        self.low = low
        self.high = high

    def sample(self, rng):
        return rng.uniform(self.low, self.high)


class Choice(Distribution):
    """Sample one of several discrete values with optional probabilities."""

    def __init__(self, values, probabilities=None):
        self.values = tuple(values)
        self.probabilities = probabilities

    def sample(self, rng):
        index = rng.choice(len(self.values), p=self.probabilities)
        return deepcopy(self.values[index])


class Perturbation(ABC):
    """Apply a sampled value to a State or StateArray relative to its nominal value."""

    def __init__(self, target, distribution, bounds=None):
        self.target = target
        self.distribution = distribution
        self._nominal = deepcopy(target.value)
        self.bounds = bounds

    @property
    def nominal(self):
        return deepcopy(self._nominal)

    def sample(self, rng):
        return self.distribution.sample(rng)

    @abstractmethod
    def _transform(self, sample):
        pass

    def apply(self, sample):
        """Apply a raw sample to the original nominal value, not the current value."""
        value = np.asarray(self._transform(sample))
        nominal = np.asarray(self._nominal)
        if value.shape != nominal.shape:
            raise ValueError(f"Expected shape {nominal.shape}; got {value.shape}.")
        if nominal.dtype.kind in "biuf":
            if value.dtype.kind not in "biuf" or not np.all(np.isfinite(value)):
                raise ValueError("Perturbed numeric values must be finite and real.")
        if self.bounds is not None:
            low, high = self.bounds
            if not ((low is None or np.all(value >= low))
                    and (high is None or np.all(value <= high))):
                raise ValueError("Perturbed value is outside its bounds.")

        self.target.value = value.item() if value.ndim == 0 else value.copy()
        return deepcopy(self.target.value)


class Factor(Perturbation):
    """Multiply the nominal value by a sampled factor."""

    def _transform(self, sample):
        return np.asarray(self._nominal, dtype=float) * sample


class Offset(Perturbation):
    """Add a sampled offset to the nominal value."""

    def _transform(self, sample):
        return np.asarray(self._nominal, dtype=float) + sample


class Absolute(Perturbation):
    """Replace the nominal value with a sampled value."""

    def _transform(self, sample):
        return sample
