"""Task 11: environment and model settings actually used for the revision runs."""
import json, os, platform, sys
import numpy as np, pandas as pd, sklearn, xgboost, scipy, shap, statsmodels, rasterio, pyproj, ee
from common import TAB, make_model, SEED
v = {'python': sys.version.split()[0], 'os': platform.platform(), 'cpu_threads': os.cpu_count(),
     'numpy': np.__version__, 'pandas': pd.__version__, 'scikit-learn': sklearn.__version__,
     'xgboost': xgboost.__version__, 'scipy': scipy.__version__, 'shap': shap.__version__,
     'statsmodels': statsmodels.__version__, 'rasterio': rasterio.__version__, 'pyproj': pyproj.__version__,
     'earthengine-api': ee.__version__, 'earth_engine_project': 'ee-festac'}
y = np.array([0, 1, 1])
p = {n: {k: (str(val) if not isinstance(val, (int, float, str, bool, type(None))) else val)
         for k, val in make_model(n, y).get_params().items()} for n in ['Logistic Regression', 'Random Forest', 'XGBoost']}
p['XGBoost']['scale_pos_weight'] = 'n_non-flood / n_flood of each fitted training set (0.98428 on the 70% split)'
json.dump(dict(versions=v, seed=SEED, class_weighting={'Logistic Regression': 'balanced', 'Random Forest': 'balanced',
          'XGBoost': 'scale_pos_weight'}, scaling='StandardScaler for logistic models only, fitted inside each training fold',
          tuning='None in the published models (fixed settings); nested tuning tested in Task 13', params=p),
          open(f'{TAB}/task11_settings.json', 'w'), indent=1)
print(json.dumps(v, indent=1))
