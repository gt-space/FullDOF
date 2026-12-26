import sys
from concurrent.futures import ProcessPoolExecutor
from importlib import import_module
from multiprocessing import get_context

from .Sampler import Sampler


class Runner:
    """Flies one flight after another with the same network, which starts the same way each time."""

    def __init__(self, network, perturbations, fly, seed):
        self.network = network
        self.sampler = Sampler(perturbations, seed)
        self.fly = fly
        self.start = network.snapshot()


    def run(self, flight):

        inputs = self.sampler.sample(flight)
        result, error = {}, ""

        try:
            self.sampler.apply(inputs)
            result = self.fly()
        except Exception as problem:
            error = f"{type(problem).__name__}: {problem}"
        finally:
            self.network.restore(self.start)
            self.sampler.apply(self.sampler.nominal)

        return flight, inputs, result, error


# ---- Several at the Same Time ---- #
def run_together(flights, workers, network, perturbations, fly, seed):
    """Each worker reads the script again, and flies the network that it makes."""

    places = [find_name(item, fly) for item in (network, perturbations, fly)]

    with ProcessPoolExecutor(workers, get_context("spawn"), start_worker, (places, seed)) as pool:
        yield from pool.map(run_in_worker, flights)


def start_worker(places, seed):
    global RUNNER
    RUNNER = Runner(*[getattr(import_module(module), name) for module, name in places], seed)


def run_in_worker(flight):
    return RUNNER.run(flight)


def find_name(item, fly):
    """The module that something is in and its name there, so that a worker can find its own."""

    for module in (fly.__module__, "__main__"):
        for name, value in vars(sys.modules[module]).items():
            if value is item:
                return module, name

    raise ValueError("With more than one worker, the network, the perturbations and fly each need a name in the script, outside of any function")
