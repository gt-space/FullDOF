# AtmosphereMapGenerator.py Modifications

First, before you do anything, download this [Zoro HDF5 Viewer extension](https://marketplace.visualstudio.com/items?itemName=zovo.hdf5-netcdf-explorer) in VSCode. It let's you directly view the contents of an HDF5 file as tables, plots, or however you want. It's very useful, esepcially since you'll need to read ATMOSPHERE_MAP.h5.

Currently, the way the atmospheric properties are calculated is by using [PyMSIS](https://pymisp.readthedocs.io/en/latest/) to create `[ATMOSPHERE_MAP.h5]`(Maps\ATMOSPHERE_MAP.h5). The map is generated using FullPlot, so it's already primed for FullFlow's Map component. When you open `ATMOSPHERE_MAP`, you'll see a layout that looks like this:

```
ATMOSPHERE_MAP.h5
└── atmosphere/
    ├── attrs
    ├── axes/
    │   └── altitude
    └── outputs/
        ├── pressure
        ├── temperature
        ├── density
        ├── gravity
        ├── speed_of_sound
        ├── dynamic_viscosity
        ├── wind_east
        ├── wind_north
        └── wind_up
```

Preserving this layout is very important. Maps provide isolation between external data sets and the 6dof. For example, ambient pressure will be used for aerodyanmic force calculations as well as thrust calculations. Once this pressure state is wired into the 6dof code, we don't want to have to change all of its instances if we start using another source for the atmospheric data. The atmospheric data will be gathered from the map, and the code that generates the map will be what changes. Therefore, the map's layout should remain constant.

This means that no matter functions, classes, or packages you call, you should aim to 

1. Use FullPlot's map generator to get the same HDF5 file format
2. Minimze the number of new imports

If you don't use FullPlot's map generator, make sure to still keep the same HDF5 organizational format.

As you can see, 