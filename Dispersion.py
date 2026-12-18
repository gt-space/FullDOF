from functools import partial

import CONFIGURATION as CONFIG
from Generators.Generate import generate

if __name__ == "__main__":
    generate()

from Flight import Solver
from Vehicle import Vehicle

from CONFIGURATION import MONTE_CARLO as MC
from MonteCarlo import Sampler, Runner


def initialize():

    Solver.initialize(
        verbose=False,
        statistics=False,
    )

    return Vehicle.snapshot()


def fly(case, lock=None):

    result = Solver.solve(
        dt=CONFIG.DT,
        t_final=CONFIG.T_FINAL,
        filename=None,
        group=f"run_{case['case_id']:06d}",
        verbose=False,
        statistics=False,
        history=MC.HISTORY,
    )

    if lock is None:
        Solver.save(MC.FILENAME)
    else:
        with lock:
            Solver.save(MC.FILENAME)

    return {
        "solver": result["solver"],
        "abort": result["events"]["abort"],
    }


def create_runner(lock=None):

    return Runner(
        uncertainties=MC.UNCERTAINTIES,
        initialize=initialize,
        restore=Vehicle.restore,
        simulate=partial(fly, lock=lock),
    )


if __name__ == "__main__":

    sampler = Sampler(MC.UNCERTAINTIES, MC.SEED)

    results = Runner.run_parallel(
        cases=sampler.sample(MC.SAMPLES),
        factory=create_runner,
        workers=MC.WORKERS,
        statistics=MC.STATISTICS,
    )
