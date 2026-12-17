class Runner:
    """Execute Monte Carlo simulation cases."""

    def __init__(self, uncertainties, initialize, restore, simulate):
        self.uncertainties = uncertainties
        self.initialize = initialize
        self.restore = restore
        self.simulate = simulate

    def run(self, cases):

        initial = self.initialize()
        results = []

        try:
            for case in cases:

                self.restore(initial)

                try:
                    for name, sample in case["samples"].items():
                        self.uncertainties[name].apply(sample)

                    result = self.simulate(case)

                    results.append({
                        **case,
                        "result": result,
                        "error": None,
                    })

                except Exception as error:
                    results.append({
                        **case,
                        "result": None,
                        "error": str(error),
                    })

        finally:
            self.restore(initial)

        return results
