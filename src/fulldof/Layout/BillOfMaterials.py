import csv


COLUMNS = ("Part Number", "Material", "Mass")


def read_bill_of_materials(filename):
    """Mass [kg] and material of one of each part, by name.

    The file is a CSV from the CAD with the columns Part Number, Material and Mass. Any others are
    ignored. The part numbers have to be the part names in the STEP file."""

    with open(filename, newline="", encoding="utf-8-sig") as file:
        rows = [[cell.strip() for cell in row] for row in csv.reader(file) if any(cell.strip() for cell in row)]

    header = [cell.lower() for cell in rows[0]] if rows else []
    missing = [column for column in COLUMNS if column.lower() not in header]

    if missing:
        raise ValueError(f"{filename} needs a column called: {', '.join(missing)}")

    name_column, material_column, mass_column = (header.index(column.lower()) for column in COLUMNS)

    parts = {}

    for row in rows[1:]:

        row = row + [""] * (len(header) - len(row))
        name = row[name_column].replace("/", "-")

        if not name:
            continue

        entry = (as_mass(row[mass_column], name, filename), row[material_column])

        # A part can be listed once for each assembly it is in
        if parts.setdefault(name, entry) != entry:
            raise ValueError(f"{name} is in {filename} twice, with a different mass or material")

    return parts


def as_mass(text, name, filename):

    if not text:
        return None

    try:
        mass = float(text)
    except ValueError:
        raise ValueError(f"The mass of {name} in {filename} is {text!r}. It has to be a number in kg.") from None

    if mass < 0.0:
        raise ValueError(f"The mass of {name} in {filename} is below zero")

    return mass
