# ---- Launch Location ---- #
LATITUDE                = 40.869075
LONGITUDE               = -119.113158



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
ATMOSPHERE_CLIMATOLOGY  = "blackrock_merra2"   # launch site statistical data set (None = pymsis alone)
ATMOSPHERE_REALIZATIONS = 100                  # number of dispered atmospheres
ATMOSPHERE_SEED         = 0                    # master seed of the dispersed atmospheres
ATMOSPHERE_REALIZATION  = 0                    # realization used if not a monte carlo (0 = mean profile)
ATMOSPHERE_WINDS        = True                 # False = still air
