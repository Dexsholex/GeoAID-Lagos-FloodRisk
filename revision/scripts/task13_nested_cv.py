"""Task 13: nested spatial CV. Outer: 5x5 blocks, seed 42 (the NB07 folds).
Inner: the outer-training points re-blocked 5x5 (seed 42) into 4 folds;
the setting with the best mean inner ROC-AUC is refitted on all outer-training
points and scored on the outer test fold."""
import itertools, json
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from xgboost import XGBClassifier
from common import *

df, y = load(); X = df[FEATURES].values
lon, lat = df['longitude'].values, df['latitude'].values
outer, _ = block_folds(lon, lat, 5, SEED)
GRIDS = {'Random Forest': [dict(max_depth=d, min_samples_leaf=l) for d, l in itertools.product([None, 10, 20], [1, 5, 20])],
         'XGBoost': [dict(max_depth=d, learning_rate=r) for d, r in itertools.product([3, 6], [0.05, 0.1])],
         'Logistic Regression': [dict(C=c) for c in (0.1, 1, 10)]}

def build(name, p, ytr):
    if name == 'Random Forest':
        return RandomForestClassifier(n_estimators=200, max_features='sqrt', min_samples_split=5, class_weight='balanced',
                                      n_jobs=-1, random_state=SEED, **p)
    if name == 'XGBoost':
        return XGBClassifier(n_estimators=200, subsample=0.8, colsample_bytree=0.8, eval_metric='logloss', n_jobs=-1,
                             random_state=SEED, scale_pos_weight=(ytr == 0).sum() / (ytr == 1).sum(), **p)
    return LogisticRegression(penalty='l2', solver='lbfgs', class_weight='balanced', max_iter=1000, random_state=SEED, **p)

def score(name, p, Xa, ya, Xb, yb):
    if name == 'Logistic Regression':
        sc = StandardScaler().fit(Xa); Xa, Xb = sc.transform(Xa), sc.transform(Xb)
    return roc_auc_score(yb, build(name, p, ya).fit(Xa, ya).predict_proba(Xb)[:, 1])

rows = []
for k in range(5):
    tr = outer != k
    inner, _ = block_folds(lon[tr], lat[tr], 5, SEED, n_folds=4)
    Xt, yt = X[tr], y[tr]
    for name, grid in GRIDS.items():
        inner_auc = [np.mean([score(name, p, Xt[inner != j], yt[inner != j], Xt[inner == j], yt[inner == j])
                              for j in range(4)]) for p in grid]
        best = grid[int(np.argmax(inner_auc))]
        rows.append(dict(outer_fold=k + 1, Model=name, chosen=json.dumps(best), inner_AUC=max(inner_auc),
                         outer_AUC=score(name, best, Xt, yt, X[~tr], y[~tr])))
        print(rows[-1], flush=True)
r = pd.DataFrame(rows); r.to_csv(f'{TAB}/task13_nested_cv.csv', index=False)
s = r.groupby('Model').agg(outer_AUC_mean=('outer_AUC', 'mean'), outer_AUC_sd=('outer_AUC', lambda v: v.std(ddof=0)))
s.to_csv(f'{TAB}/task13_nested_summary.csv'); print(s.round(3))
