"""Task 6(b): spatial-CV robustness. 10 fold assignments (seeds 0-9) x grids
3x3, 5x5, 8x8 x buffer 0 m and 500 m. With a buffer, training points within
500 m of any test point are dropped (a test block's occupied area)."""
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score
from sklearn.neighbors import KDTree
from common import *

df, y = load()
X = df[FEATURES].values
lon, lat = df['longitude'].values, df['latitude'].values
ex, ny = to_utm(lon, lat)
xy = np.column_stack([ex, ny])

rows = []
for grid in (3, 5, 8):
    # block size in km along each axis (equal-interval grid over the point extent)
    bw = (ex.max() - ex.min()) / grid / 1000
    bh = (ny.max() - ny.min()) / grid / 1000
    for seed in range(10):
        fold, _ = block_folds(lon, lat, grid, seed)
        for buf in (0, 500):
            for k in range(5):
                tr, te = fold != k, fold == k
                if buf:
                    d, _ = KDTree(xy[te]).query(xy[tr], k=1)
                    keep = np.where(tr)[0][d[:, 0] > buf]
                    tr = np.zeros(len(y), bool); tr[keep] = True
                for m in MAIN_MODELS + ['NDVI-only logistic']:
                    Xf = df[['ndvi']].values if m.startswith('NDVI') else X
                    auc = roc_auc_score(y[te], fit_predict(m, Xf[tr], y[tr], Xf[te]))
                    rows.append(dict(grid=f'{grid}x{grid}', block_w_km=bw, block_h_km=bh, seed=seed,
                                     buffer_m=buf, fold=k + 1, n_train=int(tr.sum()), n_test=int(te.sum()),
                                     model=m, ROC_AUC=auc))
        print(grid, seed, flush=True)

r = pd.DataFrame(rows)
r.to_csv(f'{TAB}/task6b_robustness_folds.csv', index=False)
s = r.groupby(['grid', 'buffer_m', 'model'], sort=False).agg(
    block_w_km=('block_w_km', 'first'), block_h_km=('block_h_km', 'first'),
    mean_train=('n_train', 'mean'), AUC_mean=('ROC_AUC', 'mean'),
    AUC_sd=('ROC_AUC', lambda v: v.std(ddof=0)), n_folds=('ROC_AUC', 'size')).reset_index()
s.to_csv(f'{TAB}/task6b_robustness_summary.csv', index=False)
print(s.round(3).to_string())
