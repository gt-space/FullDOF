import h5py
import numpy as np


class Results:
    """The file that a Monte Carlo is saved to, one flight at a time.

    inputs/         what each flight was given, by the names in the table
    outputs/        what each flight gave back, by the names in store
    traces/         anything over time, with a group for each flight
    flights/        when each one ended, and the message of any that failed

    The first row is the flight with nothing changed. One that failed has no outputs, so those are
    NaN. A slash in a name is an underscore in the file, and each table has its name as it was given."""

    def __init__(self, filename, samples, seed, perturbations):

        self.filename = filename
        self.flights = samples + 1

        with h5py.File(filename, "w") as file:

            file.attrs["samples"] = samples
            file.attrs["seed"] = seed

            for name in ("inputs", "outputs", "traces", "flights"):
                file.create_group(name)

            for item in perturbations:
                self._row(file, "inputs", item.name, 0, item.nominal)
                file["inputs"][file_name(item.name)].attrs["perturbation"] = str((item.method, *item.distribution))


    def save(self, flight, inputs, result, error):

        with h5py.File(self.filename, "a") as file:

            for name, values in inputs.items():
                self._row(file, "inputs", name, flight, values)

            self._row(file, "flights", "error", flight, error)

            if error:
                return

            times = result.get("time", ())
            self._row(file, "flights", "final_time", flight, times[-1] if len(times) else np.nan)

            for name, value in outputs_in(result).items():
                if np.ndim(value) and len(value) == len(times):
                    traces = file.require_group(f"traces/flight_{flight:06d}")
                    traces.require_dataset("time", data=times, shape=np.shape(times), dtype=float)
                    traces[file_name(name)] = value
                else:
                    self._row(file, "outputs", name, flight, value)


    def read(self, group):
        """Every table of a group, by the name it was given."""

        with h5py.File(self.filename, "r") as file:
            return {
                table.attrs["name"]: table.asstr()[()] if table.dtype.kind == "O" else table[()]
                for table in file[group].values()
            }


    def _row(self, file, group, name, flight, value):

        # One State does not need a column of its own
        if isinstance(value, list):
            value = value[0] if len(value) == 1 else np.concatenate([np.ravel(item) for item in value])

        text = np.asarray(value).dtype.kind == "U"
        tables = file[group]
        path = file_name(name)

        if path not in tables:
            tables.create_dataset(
                path,
                shape=(self.flights, *np.shape(value)),
                dtype=h5py.string_dtype() if text else float,
                fillvalue=None if text else np.nan,
            )
            tables[path].attrs["name"] = name

        tables[path][flight] = np.asarray(value, dtype=object) if text else value


# ---- A Name That Can Be Used in the File, Which Cannot Have a Slash ---- #
def file_name(name):
    return name.replace("/", "_")


# ---- What a Solve Kept, Without Its Own Records ---- #
def outputs_in(result):

    outputs = {}

    for name, value in result.items():
        if name in ("time", "solver", "events", "history", "metadata", "diagnostics"):
            continue
        if isinstance(value, dict):
            group = "" if name == "outputs" else f"{name}/"
            outputs.update({f"{group}{label}": item for label, item in outputs_in(value).items()})
        else:
            outputs[name] = value

    return outputs
