"""
Configuration file for the optimization
Modify these settings as needed
"""

# Data file paths
DATA_DIR = 'data'
LOAD_FILE = 'hh_demand.csv'
PARAMS_FILE = 'params.csv'
WEATHER_FILE = 'weather.csv'

# Optimization settings
INITIAL_GUESS = (1.0, 1.0)  # Initial guess for (PV_capacity, Battery_capacity)
# Bounds for (PV_capacity, Battery_capacity)
BOUNDS = [(0.0, 10.0), (0.0, 10.0)]
TOLERANCE = 1e-2  # Optimization tolerance
METHODS = ['Nelder-Mead', 'Powell', 'COBYLA', 'L-BFGS-B',
           'trust-constr', 'SLSQP']  # Optimization methods to use

# Output settings
RESULTS_FILE = 'optimization_results.json'
PLOT_DPI = 300
SAVE_PLOTS = True
