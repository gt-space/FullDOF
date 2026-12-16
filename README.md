# FullDOF

This is the working repo for YJSP's generalized six degrees-of-freedom vehicle simulator. 

## Installation

Install [Python](https://www.python.org) (3.14 is recommended) and an IDE of your choice. [Visual Studio Code](https://code.visualstudio.com/) is recommended.

From the repository root, run the following command to install the project dependencies.

```sh
python3 -m pip install -r requirements.txt
```

It's recommended that you create a [virtual environment](https://docs.python.org/3/library/venv.html) to install all of the required pacakges. This helps ensure that you have no issues with interpreter and package versions.

### Map generation

Set the desired switches in `Generators/Generate.py` to `True`. Running `python Flight.py` generates the selected maps before constructing the vehicle and running the simulation. All switches default to `False`. To generate maps without running a simulation, run `python -m Generators.Generate` from the repository root. Terrain is generated before atmosphere, and layout before aerodynamics, when both are selected.

Individual generators can also be run as modules, for example `python -m Generators.LayoutMapGenerator` or `python -m Generators.FluidsMapGenerator`. Existing map files remain in `Maps/`.

See [Glossary](Resources/GLOSSARY.md) for the main components, states and conventions.

### Aerodynamics maps

Flights only need `Maps/AERODYNAMICS_MAP.h5`. To regenerate it, copy `dragmodel.h5` into `Resources/` by hand (it is too large for the repository and Git ignores it), then run `python -m Generators.AerodynamicsMapGenerator`. Regenerate the map after changing the vehicle's outer shape, the nozzle exit area or `SURFACE_FINISH`. A change in mass or center of gravity does not need a new map. The simulation stops with an error if the map and the layout describe different shapes.

### Terrain maps

Run `python -m Generators.TerrainMapGenerator` from the repository root. Terrain map generation uses Copernicus GLO-30 and EGM2008. No account or API key is required. Existing HDF5 maps can be read offline. Launch elevation is interpolated directly from the terrain grid at the configured latitude and longitude. A terrain map can be reused for any launch location within its coverage; older maps with a separate pad dataset remain readable, and that dataset is ignored.

By default, DEM tiles are read over HTTPS and the geoid grid is downloaded once. On restricted networks, set `CA_BUNDLE` in the generator to an IT-provided PEM certificate bundle if required. Standard proxy environment variables are supported by the underlying HTTP clients; SSL verification remains enabled. On macOS, the Python.org installer also provides Install Certificates.command.

For offline generation, set `DEM_DIRECTORY` to a directory containing the original Copernicus tile GeoTIFFs and `GEOID_FILE` to the local [EGM2008 grid](https://cdn.proj.org/us_nga_egm08_25.tif). Use the original tile filenames from the public [Copernicus bucket](https://copernicus-dem-30m.s3.amazonaws.com/). Missing tile errors include the source URL. No DEM cache is required. Local files must cover the requested map box.

### Atmosphere maps

Run `python -m Generators.AtmosphereMapGenerator` after generating a terrain map for the configured launch location. The atmosphere map uses altitude (WGS84 ellipsoidal height), latitude and longitude at the configured launch time. Horizontal bounds follow the terrain map, with independent atmosphere grid spacing. The map stores pressure, temperature, density and speed of sound. Regenerate older maps that lack any of these outputs, or when the launch time or terrain region changes. Grid resolution, altitude bounds and assumed space-weather indices are set in the generator. Set `SPACE_WEATHER = "assumed"` for offline generation with explicit solar indices.

### HDF5 Files

FullFlow and [FullPlot](https://pypi.org/project/fullplot/), two of the main dependencies for this code, natively work with HDF5 file types (.h5). Therefore, the property maps and solution files will all be HDF5 files. To easily view them, you can online HDF5 viewers HDF5 extensions in VSCode. [NetCDF Viewer & HDF5 Viewer (NC Viewer, H5 Viewer) by Zovo](https://marketplace.visualstudio.com/items?itemName=zovo.hdf5-netcdf-explorer) is very convenient for its table and plot views, so you don't have to manually plot each time you get a new solution file. When you are ready to manually plot, use FullPlot.

### Annotations

Certain comments are used as annotations to help determine what sections of the code need edits. These annotations are color-coded and can be viewed as a tree in the sidebar. To view the comments as annotations, install the [TodoForge](https://marketplace.visualstudio.com/items?itemName=onurkarakus.todoforge) extension in VSCode.
