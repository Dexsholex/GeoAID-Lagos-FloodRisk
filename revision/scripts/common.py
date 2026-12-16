"""Shared definitions for the December 2026 revision analyses.

Everything here copies NB07 exactly (features, seed, model settings, the
5x5 block rule) so that the revision numbers are comparable with the paper.
Run scripts from the repository root:  python revision/scripts/<task>.py
"""
import os
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import (roc_auc_score, precision_score, recall_score,
                             f1_score, brier_score_loss, confusion_matrix)
from xgboost import XGBClassifier

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, 'data')
REV = os.path.join(ROOT, 'revision')
FIG = os.path.join(REV, 'figures')
TAB = os.path.join(REV, 'tables')
RDATA = os.path.join(REV, 'data')
for d in (FIG, TAB, RDATA):
    os.makedirs(d, exist_ok=True)

SEED = 42
FEATURES = ['elevation', 'slope', 'aspect', 'flow_accumulation', 'twi', 'curvature',
            'mean_annual_rainfall', 'mean_rainy_days', 'extreme_rain_freq', 'lulc', 'ndvi',
            'soil_permeability', 'distance_to_drainage', 'gpm_antecedent_rainfall']
RAINFALL = ['mean_annual_rainfall', 'mean_rainy_days', 'extreme_rain_freq', 'gpm_antecedent_rainfall']
TOPO = ['elevation', 'slope', 'aspect', 'flow_accumulation', 'twi', 'curvature']
MAIN_MODELS = ['Logistic Regression', 'Random Forest', 'XGBoost']


def load(path=None):
    df = pd.read_csv(path or os.path.join(DATA, 'feature_matrix.csv'))
    return df, df['flood_label'].astype(int).values


def make_model(name, y_fit):
    """NB07 settings. Single-feature baselines are plain logistic regressions."""
    if name == 'Random Forest':
        return RandomForestClassifier(n_estimators=200, max_features='sqrt', min_samples_split=5,
                                      class_weight='balanced', oob_score=True, n_jobs=-1,
                                      random_state=SEED)
    if name == 'XGBoost':
        spw = (y_fit == 0).sum() / (y_fit == 1).sum()
        return XGBClassifier(n_estimators=200, max_depth=6, learning_rate=0.1, subsample=0.8,
                             colsample_bytree=0.8, scale_pos_weight=spw, eval_metric='logloss',
                             n_jobs=-1, random_state=SEED)
    # Logistic Regression and the NDVI-only / elevation-only baselines
    return LogisticRegression(C=1.0, penalty='l2', solver='lbfgs', class_weight='balanced',
                              max_iter=1000, random_state=SEED)


def needs_scaling(name):
    return name not in ('Random Forest', 'XGBoost')


def block_folds(lon, lat, grid=5, seed=SEED, n_folds=5):
    """NB07 rule: equal-interval grid over the point extent; populated blocks
    shuffled with the seed and dealt into folds in turn."""
    col = np.digitize(lon, np.linspace(lon.min(), lon.max(), grid + 1)[1:-1])
    row = np.digitize(lat, np.linspace(lat.min(), lat.max(), grid + 1)[1:-1])
    block = row * grid + col
    populated = np.unique(block)
    np.random.seed(seed)
    order = np.random.permutation(populated)
    fold_of = {b: i % n_folds for i, b in enumerate(order)}
    return np.array([fold_of[b] for b in block]), block


def fit_predict(name, Xtr, ytr, Xte):
    """Fit on the training fold (scaler fitted on that fold only) and return
    the flood-class score for the test rows."""
    if name == 'No-skill prior':
        return np.full(len(Xte), ytr.mean())
    if needs_scaling(name):
        sc = StandardScaler().fit(Xtr)
        Xtr, Xte = sc.transform(Xtr), sc.transform(Xte)
    m = make_model(name, ytr).fit(Xtr, ytr)
    return m.predict_proba(Xte)[:, 1]


def metrics(y, p):
    pred = (p >= 0.5).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    auc = roc_auc_score(y, p) if len(np.unique(y)) == 2 else np.nan
    return dict(TN=tn, FP=fp, FN=fn, TP=tp, ROC_AUC=auc,
                Precision=precision_score(y, pred, zero_division=0),
                Recall=recall_score(y, pred, zero_division=0),
                Specificity=tn / (tn + fp) if (tn + fp) else np.nan,
                F1=f1_score(y, pred, zero_division=0),
                Brier=brier_score_loss(y, p))


def to_utm(lon, lat):
    from pyproj import Transformer
    t = Transformer.from_crs('EPSG:4326', 'EPSG:32631', always_xy=True)
    return t.transform(lon, lat)


def versions():
    import sys, sklearn, xgboost, scipy
    return {'python': sys.version.split()[0], 'numpy': np.__version__, 'pandas': pd.__version__,
            'scikit-learn': sklearn.__version__, 'xgboost': xgboost.__version__,
            'scipy': scipy.__version__}
