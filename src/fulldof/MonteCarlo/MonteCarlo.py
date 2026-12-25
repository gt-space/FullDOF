from collections.abc import Callable

from fullflow import Network
from rich.progress import track

from .Results import Results
from .Runner import Runner, run_together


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
        runner = Runner(network, perturbations, fly, seed)
        results = Results(filename, samples, seed, perturbations, runner.sampler.nominal)
        flights = range(samples + 1)

        if workers > 1:
            finished = run_together(flights, workers, network, perturbations, fly, seed)
        else:
            finished = map(runner.run, flights)

        for record in track(finished, description="Monte Carlo", total=len(flights)):
            results.save(*record)

        self.filename = filename
        self.inputs = results.read("inputs")
        self.outputs = results.read("outputs")
        self.errors = results.read("flights")["error"]

        failed = sum(bool(error) for error in self.errors)
        print(f"Saved {len(flights)} flights to {filename}" + (f". {failed} of them failed" if failed else ""))
