# FullDOF

This is the working repo for YJSP's generalized six degrees-of-freedom vehicle simulator. 

## Installation

Install [Python](https://www.python.org) (3.14 is recommended) and an IDE of your choice. [Visual Studio Code](https://code.visualstudio.com/) is recommended.

From the repository root, run the following command to install the project dependencies.

```sh
python3 -m pip install -r requirements.txt
```

It's recommended that you create a [virtual environment](https://docs.python.org/3/library/venv.html) to install all of the required pacakges. This helps ensure that you have no issues with interpreter and package versions.

To generate new property maps, install the additional dependencies:

```sh
python3 -m pip install -r requirements-maps.txt
```

Terrain map generation downloads Copernicus GLO-30 tiles and the EGM2008 geoid grid. No account or API key is required. The committed terrain map can be read offline.

### HDF5 Files

FullFlow and [FullPlot](https://pypi.org/project/fullplot/), two of the main dependencies for this code, natively work with HDF5 file types (.h5). Therefore, the property maps and solution files will all be HDF5 files. To easily view them, you can online HDF5 viewers HDF5 extensions in VSCode. [NetCDF Viewer & HDF5 Viewer (NC Viewer, H5 Viewer) by Zovo](https://marketplace.visualstudio.com/items?itemName=zovo.hdf5-netcdf-explorer) is very convenient for its table and plot views, so you don't have to manually plot each time you get a new solution file. When you are ready to manually plot, use FullPlot.

### Annotations

Certain comments are used as annotations to help determine what sections of the code need edits. These annotations are color-coded and can be viewed as a tree in the sidebar. To view the comments as annotations, install the [TodoForge](https://marketplace.visualstudio.com/items?itemName=onurkarakus.todoforge) extension in VSCode.
