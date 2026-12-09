# ---- Launch Location ---- #
LATITUDE                = 40.869075
LONGITUDE               = -119.113158
ELEVATION               = 1191.0



# ---- Launch Time ---- #
TIMEZONE                = 'America/Los_Angeles'
YEAR                    = 2027
MONTH                   = 5
DAY                     = 27
HOUR                    = 8
MINUTE                  = 0
SECOND                  = 0



# ---- Launch Rail ---- #
RAIL_LENGTH             = 15.0
RAIL_INCLINATION        = 90.0
RAIL_HEADING            = 0.0




# ---- Atmosphere ---- #
AMBIENT_PRESSURE        = 101325
ATMOSPHERE_MAX_ALTITUDE = 200000.0
ATMOSPHERE_RESOLUTION   = 100.0

ATMOSPHERE_CLIMATOLOGY  = "blackrock_merra2"   # openatm site climatology (None: NRLMSIS alone)
ATMOSPHERE_ROUGHNESS    = 0.0005               # ground roughness length [m]; playa ~0.0005, desert scrub ~0.03
ATMOSPHERE_WINDS        = True                 # fly through the map's winds (False: still air)
ATMOSPHERE_REALIZATIONS = 0                    # dispersed atmospheres written after the mean
ATMOSPHERE_SEED         = 0                    # master seed of the dispersed atmospheres

F107  = 150.0
F107A = 150.0
AP    = 4.0