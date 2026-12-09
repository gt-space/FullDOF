# FullDOF

This is the working repo for YJSP's generalized six degrees-of-freedom vehicle simulator. 

## Installation

Install [Python](https://www.python.org) (3.14 is recommended) and an IDE of your choice. [Visual Studio Code](https://code.visualstudio.com/) is recommended.

From the repository root, run the following command to install the project dependencies.

```sh
python3 -m pip install -r requirements.txt
```

It's recommended that you create a [virtual environment](https://docs.python.org/3/library/venv.html) to install all of the required pacakges. This helps ensure that you have no issues with interpreter and package versions.

### HDF5 Files

FullFlow and [FullPlot](https://pypi.org/project/fullplot/), two of the main dependencies for this code, natively work with HDF5 file types (.h5). Therefore, the property maps and solution files will all be HDF5 files. To easily view them, you can online HDF5 viewers HDF5 extensions in VSCode. [NetCDF Viewer & HDF5 Viewer (NC Viewer, H5 Viewer) by Zovo](https://marketplace.visualstudio.com/items?itemName=zovo.hdf5-netcdf-explorer) is very convenient for its table and plot views, so you don't have to manually plot each time you get a new solution file. When you are ready to manually plot, use FullPlot.

## Coordinate Frames

**Inertial frame: ECI.** Origin at Earth's centre, +Z along the spin axis (north), +X through the prime meridian at launch (t = 0). It coincides with ECEF at launch and does not rotate. Position, velocity, acceleration and the attitude quaternion (body to ECI, scalar first) are in this frame. Earth's rotation, the WGS84 ellipsoid and J2 gravitation are in `Environment/WGS84.py`. There are no Coriolis or centrifugal terms to add: on the pad the vehicle starts moving with the Earth, and those effects follow from that.

**Earth-relative outputs.** `Environment/Earth.py` converts the ECI state to geodetic latitude, longitude and height, altitude above the pad (the atmosphere map's axis), velocity relative to the ground in local East-North-Up, and position relative to the pad in the pad's East-North-Up frame. Winds are given in local East-North-Up.

**Body frame.** Origin at the dry CG. +X out of the nose (the roll axis); +Y and +Z lateral, right-handed. On the rail the body is at yaw = rail heading, pitch = rail inclination and roll = 0 from local North-East-Down, so +Y is horizontal and +Z points downrange and down. Angle of attack is in the X-Z plane, `atan2(w, u)`; sideslip is toward +Y. `Maps/LAYOUT_MAPS.h5` uses the same axes (schema version 3).
