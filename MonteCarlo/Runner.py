from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context

__all__ = ["Runner"]


_worker = None
_initial = None


def _initialize_worker(factory, lock):
    global _worker, _initial

    _worker = factory(lock)
    _initial = _worker.initialize()


def _run_worker(case):
    return _worker.run_case(case, _initial)


class Runner:
    """Execute Monte Carlo simulation cases."""

    def __init__(self, uncertainties, initialize, restore, simulate):
        self.uncertainties = uncertainties
        self.initialize = initialize
        self.restore = restore
        self.simulate = simulate

    def run_case(self, case, initial):

        self.restore(initial)

        try:
            for name, sample in case["samples"].items():
                self.uncertainties[name].apply(sample)

            return {
                **case,
                "result": self.simulate(case),
                "error": None,
            }

        except Exception as error:
            return {
                **case,
                "result": None,
                "error": str(error),
            }

    def run(self, cases):

        initial = self.initialize()

        try:
            return [
                self.run_case(case, initial)
                for case in cases
            ]

        finally:
            self.restore(initial)

    @staticmethod
    def run_parallel(cases, factory, workers=1):
        """Execute cases in independent processes using the spawn context."""

        if workers == 1:
            return factory(None).run(cases)

        context = get_context("spawn")
        lock = context.Lock()

        with ProcessPoolExecutor(
            max_workers=workers,
            mp_context=context,
            initializer=_initialize_worker,
            initargs=(factory, lock),
        ) as pool:

            return list(pool.map(_run_worker, cases))
