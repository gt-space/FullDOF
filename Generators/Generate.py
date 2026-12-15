# ---- Maps to Generate ---- #
LAYOUT = False
FLUIDS = False
TERRAIN = False
ATMOSPHERE = False


def generate():
    if LAYOUT:
        from .LayoutMapGenerator import main
        main()

    if FLUIDS:
        from .FluidsMapGenerator import generate as generate_fluids
        generate_fluids()

    if TERRAIN:
        from .TerrainMapGenerator import generate as generate_terrain
        generate_terrain()

    if ATMOSPHERE:
        from .AtmosphereMapGenerator import generate as generate_atmosphere
        generate_atmosphere()


if __name__ == "__main__":
    generate()
