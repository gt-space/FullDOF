import numpy as np


class Sampler:
    """Generate reproducible Monte Carlo cases."""

    def __init__(self, uncertainties, seed=None):
        self.uncertainties = uncertainties
        self.seed = seed

        targets = [id(perturbation.target) for perturbation in uncertainties.values()]
        if len(targets) != len(set(targets)):
            raise ValueError("Each uncertainty must have a unique target.")

    def sample(self, n):
        rng = np.random.default_rng(self.seed)
        cases = []

        for i, seed in enumerate(rng.integers(0, 2**63 - 1, size=n), start=1):
            case_rng = np.random.default_rng(seed)

            cases.append({
                "case_id": i,
                "seed": int(seed),
                "samples": {
                    name: perturbation.sample(case_rng)
                    for name, perturbation in self.uncertainties.items()
                },
            })

        return cases
