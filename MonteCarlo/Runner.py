from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import timedelta
from multiprocessing import get_context
from time import monotonic

__all__ = ["Runner"]


_worker = None
_initial = None


def _initialize_worker(factory, lock):
    global _worker, _initial

    _worker = factory(lock)
    _initial = _worker.initialize()


def _run_worker(case):
    return _worker.run_case(case, _initial)


class _Progress:
    """Report campaign progress from the main process."""

    def __init__(self, total):
        self.total = total
        self.completed = 0
        self.errors = 0
        self.start = monotonic()

    def show(self):
        elapsed = monotonic() - self.start
        fraction = self.completed / self.total if self.total else 1.0
        eta = (
            str(timedelta(seconds=int(elapsed * (1 - fraction) / fraction)))
            if fraction else "--"
        )
        message = (
            f"Monte Carlo: {self.completed}/{self.total} ({fraction:.1%})"
            f" | Elapsed: {timedelta(seconds=int(elapsed))}"
            f" | ETA: {eta} | Errors: {self.errors}"
        )
        print(message, flush=True)

    def update(self, result):
        self.completed += 1
        self.errors += result["error"] is not None
        self.show()


class Runner:
    """Execute Monte Carlo simulation cases."""

    def __init__(self, uncertainties, initialize, restore, simulate):
        self.uncertainties = uncertainties
        self.initialize = initialize
        self.restore = restore
        self.simulate = simulate

    def run_case(self, case, initial):

        self.restore(initial)
        inputs = {}

        try:
            for name, sample in case["samples"].items():
                inputs[name] = self.uncertainties[name].apply(sample)

            return {
                **case,
                "inputs": inputs,
                "result": self.simulate(case),
                "error": None,
            }

        except Exception as error:
            return {
                **case,
                "inputs": inputs,
                "result": None,
                "error": str(error),
            }

    def run(self, cases, on_complete=None):

        initial = self.initialize()
        results = []

        try:
            for case in cases:
                result = self.run_case(case, initial)
                results.append(result)
                if on_complete is not None:
                    on_complete(result)
            return results

        finally:
            self.restore(initial)

    @staticmethod
    def run_parallel(cases, factory, workers=1, statistics=False, on_complete=None):
        """Run cases and pass each completed record to the parent callback."""

        cases = list(cases)
        progress = _Progress(len(cases)) if statistics else None

        if progress is not None:
            progress.show()

        def complete(result):
            if on_complete is not None:
                on_complete(result)
            if progress is not None:
                progress.update(result)

        if workers == 1:
            return factory(None).run(cases, complete)

        context = get_context("spawn")
        lock = context.Lock()
        results = [None] * len(cases)

        with ProcessPoolExecutor(
            max_workers=workers,
            mp_context=context,
            initializer=_initialize_worker,
            initargs=(factory, lock),
        ) as pool:

            futures = {
                pool.submit(_run_worker, case): index
                for index, case in enumerate(cases)
            }

            for future in as_completed(futures):
                result = future.result()
                results[futures[future]] = result
                complete(result)

        return results
