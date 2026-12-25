import sys
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from importlib import import_module
from multiprocessing import get_context

from fullflow import Network
from rich.progress import track

from .Perturbation import Perturbation
from .Results import Results


class MonteCarlo:
    """Fly many times, with different values each time.

    network             the Network that fly solves
    perturbations       a table of what to change:

                            PERTURBATIONS = {
                                "Drag":  (DRAG_FACTOR, "factor", "normal", 1.0, 0.05),
                                "Parts": (PART_MASSES, "factor", "normal", 1.0, 0.02),
                                "Angle": (ANGLE,       "offset", "uniform", -0.01, 0.01),
                                "Wind":  (WIND_GROUP,  "choice", ["wind_0001", "wind_0002"]),
                            }

                        First is a State, or a list of them that each get a draw of their own. Then how
                        the draw is used: factor, offset, absolute or choice. Last is the distribution
                        and its numbers, which can be any of those in a NumPy random Generator.
    fly                 a function that solves the network and returns the result. What it stores with
                        history="minimal" is what gets saved. It can also return its own dictionary.
    samples             how many flights, besides the first one that has nothing changed
    seed                the same seed gives the same flights, however many there are
    workers             how many to fly at the same time. With more than one, the script is read again
                        by each of them, so make the MonteCarlo under if __name__ == "__main__".
    filename            where to save it

    inputs, outputs     what went into each flight and what came out, by name, with a row for each
    errors              the message of each flight that failed, and nothing for the others

    The network is put back to how it was before every flight, and at the end."""

    def __init__(
        self,
        network: Network,
        perturbations: dict,
        fly: Callable,
        samples: int,
        seed: int = 0,
        workers: int = 1,
        filename: str = "MONTE_CARLO.h5",
    ):
        table = read_table(perturbations)
        results = Results(filename, samples, seed, table)
        flights = range(samples + 1)

        if workers > 1:
            places = [find_name(item, fly) for item in (network, perturbations, fly)]
            finished = fly_together(flights, workers, (places, seed))
        else:
            finished = map(Pilot(network, table, fly, seed).fly_one, flights)

        for record in track(finished, description="Monte Carlo", total=len(flights)):
            results.save(*record)

        self.filename = filename
        self.inputs = results.read("inputs")
        self.outputs = results.read("outputs")
        self.errors = results.read("flights")["error"]

        failed = sum(bool(error) for error in self.errors)
        print(f"Saved {len(flights)} flights to {filename}" + (f". {failed} of them failed" if failed else ""))


class Pilot:
    """Flies one flight after another with the same network."""

    def __init__(self, network, table, fly, seed):
        self.network = network
        self.table = table
        self.fly = fly
        self.seed = seed
        self.start = network.snapshot()


    def fly_one(self, flight):

        inputs = {item.name: item.draw(self.seed, flight) for item in self.table}
        result, error = {}, ""

        try:
            for item in self.table:
                item.set(inputs[item.name])
            result = self.fly()
        except Exception as problem:
            error = f"{type(problem).__name__}: {problem}"
        finally:
            self.network.restore(self.start)
            for item in self.table:
                item.set(item.nominal)

        return flight, inputs, result, error


def read_table(perturbations):

    table = [Perturbation(name, *line) for name, line in perturbations.items()]
    owners = {}

    for item in table:
        for state in item.states:
            if id(state) in owners:
                raise ValueError(f"{owners[id(state)]} and {item.name} both change the same State")
            owners[id(state)] = item.name

    return table


# ---- Several at the Same Time ---- #
def fly_together(flights, workers, arguments):

    with ProcessPoolExecutor(workers, get_context("spawn"), start_worker, arguments) as pool:
        yield from pool.map(fly_in_worker, flights)


def start_worker(places, seed):
    """Each worker reads the script again, and flies the network that it makes."""

    global PILOT

    network, perturbations, fly = [getattr(import_module(module), name) for module, name in places]
    PILOT = Pilot(network, read_table(perturbations), fly, seed)


def fly_in_worker(flight):
    return PILOT.fly_one(flight)


def find_name(item, fly):
    """The module that something is in and its name there, so that a worker can find its own."""

    for module in (fly.__module__, "__main__"):
        for name, value in vars(sys.modules[module]).items():
            if value is item:
                return module, name

    raise ValueError("With more than one worker, the network, the perturbations and fly each need a name in the script, outside of any function")
