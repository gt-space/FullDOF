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

            outputs, diagnostics = self.results.summarize(self.fly())
        except Exception as error:
            return index, applied, {}, {"error": str(error)}

        return index, applied, outputs, diagnostics


# Spawned processes keep the network local and exchange only case data.
def _initialize_worker(initialize, fly, results):
    global _worker
    _worker = _Worker(initialize, fly, results)


def _run_case(case):
    return _worker.run_case(case)


class Runner:
    """Coordinate serial or parallel flights and save results as they finish."""

    def __init__(self, config, initialize, fly):
        self.config = config
        self.initialize = initialize
        self.fly = fly

    def _execute(self, cases, results, nominal):
        """Keep at most two pending flights per worker."""

        workers = self.config.MONTE_CARLO_WORKERS
        args = (self.initialize, self.fly, results)
        if workers == 1:
            worker = _Worker(*args)
            try:
                yield from map(worker.run_case, cases)
            finally:
                worker.restore()
                for name, value in nominal.items():
                    getattr(worker.model, name).value = value
            return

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
        results.start(sampler, samples)
        print(f"Saving Monte Carlo results to {results.filename}", flush=True)
        print("Summary outputs:", *results.fields, sep="\n  ", flush=True)

        total = samples + 1
        errors = 0
        start = monotonic()
        print(f"Monte Carlo: 0/{total} (0.0%) | Elapsed: 0:00:00 | ETA: -- | Errors: 0", flush=True)

        flights = self._execute(cases, results, sampler.nominal)
        for completed, (index, inputs, outputs, diagnostics) in enumerate(flights, 1):
            results.save_case(index, inputs, outputs, diagnostics)
            errors += "error" in diagnostics
            elapsed = monotonic() - start
            eta = elapsed * (total - completed) / completed
            print(
                f"Monte Carlo: {completed}/{total} ({completed / total:.1%})"
                f" | Elapsed: {timedelta(seconds=int(elapsed))}"
                f" | ETA: {timedelta(seconds=int(eta))} | Errors: {errors}",
                flush=True,
            )
        return results.filename
