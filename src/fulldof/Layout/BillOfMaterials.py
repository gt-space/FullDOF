import csv
import re

from scipy.constants import gram, ounce, pound, slinch, slug


NAMES = ("part number", "part name", "name")
UNITS = {
    "kg": 1.0, "g": gram, "lb": pound, "lbs": pound, "lbm": pound, "oz": ounce, "slug": slug, "slinch": slinch,
}

NUMBER = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?"


def read_bill_of_materials(filename, part_names, mass_unit):
    """Mass, in the mass unit, and material of one of each part, by name.

    The file is a CSV or text file from the CAD, with these columns. Any others are ignored.

        Part Number     has to be the name of the part in the STEP file. The column can also be called
                        Part Name or Name, and if there are several, the one that fits best is used.
        Material        can be left empty
        Mass            of one part, with its unit. That is either in the cell, such as 2.44 kg, or in
                        the heading, such as Mass [kg]. It can be in kg, g, lb, oz, slug or
                        slinch, whatever the mass unit is.

    Rows that are not parts in the STEP file, such as assemblies, are ignored."""

    if mass_unit not in UNITS:
        raise ValueError(f"The mass unit has to be one of: {', '.join(UNITS)}")

    part_names = set(part_names)
    heading, rows, separator = read_rows(filename)

    mass_column, heading_unit = find_mass(heading)
    material_column = heading.index("material")
    name_column = max(
        (heading.index(name) for name in NAMES if name in heading),
        key=lambda column: len({as_name(row[column]) for row in rows} & part_names),
    )

    parts = {}

    for row in rows:

        name = as_name(row[name_column])

        if name not in part_names:
            continue

        # Where columns are separated by semicolons, a comma is a decimal point
        text = row[mass_column].replace(",", ".") if separator == ";" else row[mass_column]
        entry = (as_mass(text, heading_unit, name, filename, mass_unit), row[material_column])

        # A part can be listed once for each assembly it is in
        if parts.setdefault(name, entry) != entry:
            raise ValueError(f"{name} is in {filename} twice, with a different mass or material")

    return parts


# ---- Finding the Headings ---- #
def read_rows(filename):
    """The headings in lower case, the rows under them, and what separates the columns."""

    with open(filename, newline="", encoding="utf-8-sig", errors="replace") as file:
        lines = file.readlines()

    for separator in (",", "\t", ";"):

        rows = [[cell.strip() for cell in row] for row in csv.reader(lines, delimiter=separator)]

        for i, row in enumerate(rows):      # there can be a title above the headings

            heading = [cell.lower() for cell in row]

            if find_mass(heading) and "material" in heading and any(name in heading for name in NAMES):
                return heading, [row + [""] * (len(heading) - len(row)) for row in rows[i + 1:]], separator

    raise ValueError(
        f"{filename} needs these three columns: Part Number, Material and Mass. "
        "Mass can have a unit after it, such as Mass [kg]."
    )


def find_mass(heading):
    """Which column has the mass, and the unit in its heading if there is one."""

    for column, text in enumerate(heading):

        match = re.fullmatch(rf"mass\W*({'|'.join(UNITS)})?\W*", text)

        if match:
            return column, match[1]

    return None


# ---- Reading One Cell ---- #
def as_name(text):
    return text.replace("/", "-")       # the map uses / between an assembly and its parts


def as_mass(text, heading_unit, name, filename, mass_unit):

    if not text:
        return None

    match = re.fullmatch(rf"({NUMBER})\s*([a-z]*)", text.lower())
    problem = f"The mass of {name} in {filename} is {text!r}."

    if not match:
        raise ValueError(f"{problem} It has to be a number and a unit, such as 2.44 kg.")

    unit = match[2] or heading_unit

    if not unit:
        raise ValueError(f"{problem} It needs a unit, either there or in the heading, such as Mass [kg].")

    if unit not in UNITS:
        raise ValueError(f"{problem} The unit has to be one of: {', '.join(UNITS)}")

    if float(match[1]) < 0.0:
        raise ValueError(f"{problem} It cannot be below zero.")

    return float(match[1]) * UNITS[unit] / UNITS[mass_unit]
