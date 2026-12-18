import CONFIGURATION as CONFIG
from Generators.Generate import generate

if __name__ == "__main__":
    generate()

from Flight import Solver
from Vehicle import Vehicle
from MonteCarlo import Runner


def initialize():
    """Prepare the nominal snapshot once per worker."""

    Solver.initialize(
        verbose=False,
        statistics=False,
    )

    return Vehicle.snapshot()


def fly():
    """Run one flight and return its FullFlow summary."""

    return Solver.solve(
        dt=CONFIG.DT,
        t_final=CONFIG.T_FINAL,
        filename=None,
        verbose=False,
        statistics=False,
        history="summary",
    )


def run():
    """Run the configured dispersion campaign."""

    return Runner(CONFIG, initialize, fly).run()


if __name__ == "__main__":
    run()
