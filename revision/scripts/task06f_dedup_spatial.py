"""Task 6(f), added at internal review: 5x5 spatial CV (seed 42) after removing
duplicate feature vectors. Rows whose 14 features repeat are collapsed to one;
groups that carry both labels (345) are dropped, since their label is undefined."""
import numpy as np, pandas as pd
from sklearn.metrics import roc_auc_score
from common import *

df, y = load(); df = df.assign(flood_label=y)
key = df[FEATURES].round(10).astype(str).agg('|'.join, axis=1)
g = df.groupby(key)['flood_label'].nunique()
mixed = key.map(g) > 1
d = df[~mixed].loc[~key[~mixed].duplicated()].reset_index(drop=True)
yd = d['flood_label'].values
fold, _ = block_folds(d['longitude'].values, d['latitude'].values, 5, SEED)
rows = []
for m in MAIN_MODELS + ['NDVI-only logistic']:
    cols = ['ndvi'] if m.startswith('NDVI') else FEATURES
    a = [roc_auc_score(yd[fold == k], fit_predict(m, d[cols].values[fold != k], yd[fold != k], d[cols].values[fold == k]))
         for k in range(5)]
    rows.append(dict(Model=m, n=len(d), n_flood=int(yd.sum()), AUC_mean=np.mean(a), AUC_sd=np.std(a)))
r = pd.DataFrame(rows); r.to_csv(f'{TAB}/task6f_dedup_spatial.csv', index=False); print(r.round(3).to_string())
