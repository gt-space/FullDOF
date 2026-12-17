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


def fly(case):

    return Solver.solve(
        dt=CONFIG.DT,
        t_final=CONFIG.T_FINAL,
        filename=MC.FILENAME,
        group=f"run_{case['case_id']:06d}",
        verbose=False,
        statistics=False,
        history=MC.HISTORY,
    )


if __name__ == "__main__":

    sampler = Sampler(MC.UNCERTAINTIES, MC.SEED)

    runner = Runner(
        uncertainties=MC.UNCERTAINTIES,
        initialize=initialize,
        restore=Vehicle.restore,
        simulate=fly,
    )

    results = runner.run(sampler.sample(MC.SAMPLES))
