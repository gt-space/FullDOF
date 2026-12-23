import subprocess
import sys
from pathlib import Path


# ---- Maps to Generate ---- #
LAYOUT = False
AERODYNAMICS = False  # needs Resources/dragmodel.h5, which is not in the repository
FLUIDS = False
ENGINE = False
TERRAIN = False
ATMOSPHERE = False


def generate():
    if LAYOUT:
        from .LayoutMapGenerator import main
        main()

    if AERODYNAMICS:
        from .AerodynamicsMapGenerator import generate as generate_aerodynamics
        generate_aerodynamics()

    if FLUIDS:
        from .FluidsMapGenerator import generate as generate_fluids
        generate_fluids()

    if ENGINE:
        # Run as its own process: its parallel workers re-import the main script, and
        # Flight.py would build the whole vehicle in each one.
        subprocess.run(
            [sys.executable, "-m", "Generators.EngineMapGenerator"],
            cwd=Path(__file__).resolve().parents[1],
            check=True,
        )

    if TERRAIN:
        from .TerrainMapGenerator import generate as generate_terrain
        generate_terrain()

    if ATMOSPHERE:
        from .AtmosphereMapGenerator import generate as generate_atmosphere
        generate_atmosphere()


if __name__ == "__main__":
    generate()
