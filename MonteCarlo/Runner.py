from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from datetime import timedelta
from itertools import islice
from multiprocessing import get_context
from time import monotonic

from .Results import Results
from .Sampler import Sampler


class _Worker:
    """Own one process's initialized model and run its assigned cases."""

    def __init__(self, initialize, fly, results):
        import Vehicle as model

        self.model = model
        self.initial = initialize()
        self.fly = fly
        self.results = results
        results.validate(model.Vehicle)

    def restore(self):
        self.model.Vehicle.restore(self.initial)

    def run_case(self, case):
        """Reset the model before applying the case's absolute inputs."""

        index, inputs = case
        self.restore()
        applied = {}
        try:
            for name, value in inputs.items():
                target = getattr(self.model, name)
                target.value = value
                applied[name] = target.value

            flight = self.fly()
            record = self.results.collect(flight)
        except Exception as error:
            record = {"diagnostics": {"error": str(error)}}

        return index, {"inputs": applied, **record}


# Spawned processes keep the network local and exchange only case data.
def _initialize_worker(initialize, fly, results):
    global _worker
    _worker = _Worker(initialize, fly, results)


def _run_case(case):
    return _worker.run_case(case)


def _parallel(cases, workers, args):
    """Submit at most two cases per worker to bound memory for large traces."""

    with ProcessPoolExecutor(
        max_workers=workers,
        mp_context=get_context("spawn"),
        initializer=_initialize_worker,
        initargs=args,
    ) as pool:
        pending = {pool.submit(_run_case, case) for case in islice(cases, 2 * workers)}
        while pending:
            done, pending = wait(pending, return_when=FIRST_COMPLETED)
            for future in done:
                yield future.result()
            pending.update(pool.submit(_run_case, case) for case in islice(cases, len(done)))


class Runner:
    """Coordinate the campaign and save each completed case in the parent."""

    def __init__(self, config, initialize, fly):
        self.config = config
        self.initialize = initialize
        self.fly = fly

    def _execute(self, cases, results, nominal):
        """Run cases in the pool or restore the current process after serial use."""

        workers = self.config.MONTE_CARLO_WORKERS
        args = self.initialize, self.fly, results
        if workers > 1:
            yield from _parallel(cases, workers, args)
            return

        worker = _Worker(*args)
        try:
            yield from map(worker.run_case, cases)
        finally:
            worker.restore()
            for name, value in nominal.items():
                getattr(worker.model, name).value = value

    def run(self):
        """Run the nominal reference and all dispersed cases."""

        import Vehicle as model

        config = self.config
        samples = config.MONTE_CARLO_SAMPLES
        if config.MONTE_CARLO_WORKERS < 1 or samples < 0:
            raise ValueError("Specify at least one worker and a nonnegative sample count.")

        results = Results(model.Vehicle, config.MONTE_CARLO_OUTPUTS)
        sampler = Sampler(model, config.DISPERSIONS, config.MONTE_CARLO_SEED)
        cases = sampler.sample(samples)
        results.start(sampler, samples, config.MONTE_CARLO_FILENAME)
        statistics = getattr(config, "MONTE_CARLO_STATISTICS", True)
        if statistics:
            print(f"Saving Monte Carlo results to {results.filename}", flush=True)
            print("Selected outputs:", *results.fields, sep="\n  ", flush=True)
            total = samples + 1
            start = monotonic()
            errors = 0
            _progress(0, total, start, errors)

        flights = self._execute(cases, results, sampler.nominal)
        for completed, (index, record) in enumerate(flights, 1):
            results.save_case(index, record)
            if statistics:
                errors += "error" in record["diagnostics"]
                _progress(completed, total, start, errors)

        return results.filename


def _progress(completed, total, start, errors):
    elapsed = monotonic() - start
    eta = timedelta(seconds=int(elapsed * (total - completed) / completed)) if completed else "--"
    print(
        f"Monte Carlo: {completed}/{total} ({completed / total:.1%})"
        f" | Elapsed: {timedelta(seconds=int(elapsed))}"
        f" | ETA: {eta} | Errors: {errors}",
        flush=True,
    )
