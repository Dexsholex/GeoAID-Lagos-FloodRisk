"""Task 6 (a, c, d, e) and Task 7: spatial-block evaluation, paired comparison,
random split with and without duplicate feature vectors, fold map, calibration."""
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy.stats import wilcoxon
from sklearn.model_selection import train_test_split
from sklearn.calibration import calibration_curve
from sklearn.metrics import roc_auc_score, brier_score_loss
from common import *

df, y = load()
X = df[FEATURES].values
lon, lat = df['longitude'].values, df['latitude'].values
fold, block = block_folds(lon, lat, 5, SEED)

# ── 6(a) per-fold table, 5x5, seed 42 ──────────────────────────────────────
MODELS_6A = {'Logistic Regression': FEATURES, 'Random Forest': FEATURES, 'XGBoost': FEATURES,
             'NDVI-only logistic': ['ndvi'], 'Elevation-only logistic': ['elevation'],
             'No-skill prior': FEATURES}
rows, oof = [], {m: np.full(len(df), np.nan) for m in MODELS_6A}
for k in range(5):
    tr, te = fold != k, fold == k
    for name, feats in MODELS_6A.items():
        Xf = df[feats].values
        p = fit_predict(name, Xf[tr], y[tr], Xf[te])
        oof[name][te] = p
        r = dict(Model=name, Fold=k + 1, n_test=int(te.sum()),
                 flood_share_test=100 * y[te].mean(), **metrics(y[te], p))
        rows.append(r)
per_fold = pd.DataFrame(rows)
summ = per_fold.groupby('Model', sort=False)[['ROC_AUC', 'Precision', 'Recall', 'Specificity', 'F1', 'Brier']] \
               .agg(['mean', lambda s: s.std(ddof=0)])
summ.columns = [f"{a}_{'mean' if b == 'mean' else 'sd'}" for a, b in summ.columns]
per_fold.to_csv(f'{TAB}/task6a_per_fold.csv', index=False)
summ.to_csv(f'{TAB}/task6a_summary.csv')
pd.DataFrame(oof).assign(fold=fold + 1, block=block, flood_label=y,
                         longitude=lon, latitude=lat).to_csv(f'{RDATA}/oof_predictions_5x5_seed42.csv', index=False)
print(per_fold.round(3).to_string())
print(summ.round(3).to_string())

# ── 6(c) paired comparison: 5x5, seeds 0-9, no buffer (50 folds) ───────────
fold_auc = {m: [] for m in MAIN_MODELS}
for s in range(10):
    f_s, _ = block_folds(lon, lat, 5, s)
    for k in range(5):
        tr, te = f_s != k, f_s == k
        for m in MAIN_MODELS:
            fold_auc[m].append(roc_auc_score(y[te], fit_predict(m, X[tr], y[tr], X[te])))
fa = pd.DataFrame(fold_auc)
fa.to_csv(f'{TAB}/task6c_fold_auc_5x5_seeds0-9.csv', index=False)
pairs = []
for a, b in [('Random Forest', 'Logistic Regression'), ('Random Forest', 'XGBoost'),
             ('XGBoost', 'Logistic Regression')]:
    d = fa[a] - fa[b]
    pairs.append(dict(Comparison=f'{a} vs {b}', n_folds=len(d), mean_AUC_diff=d.mean(),
                      sd_diff=d.std(ddof=0), wins=int((d > 0).sum()), wilcoxon_p=wilcoxon(fa[a], fa[b]).pvalue))
pairs = pd.DataFrame(pairs)
pairs.to_csv(f'{TAB}/task6c_paired.csv', index=False)
print(pairs.round(4).to_string())

# ── 6(d) random split with and without duplicate feature vectors ──────────
def random_split_auc(d):
    Xd, yd = d[FEATURES].values, d['flood_label'].astype(int).values
    Xa, Xb, ya, yb = train_test_split(Xd, yd, test_size=0.30, stratify=yd, random_state=SEED)
    return {m: roc_auc_score(yb, fit_predict(m, Xa, ya, Xb)) for m in MAIN_MODELS} | \
           {'n': len(d), 'n_train': len(ya), 'n_test': len(yb)}
dedup = df.drop_duplicates(subset=FEATURES, keep='first')
rs = pd.DataFrame([dict(Data='All samples', **random_split_auc(df)),
                   dict(Data='Duplicate feature vectors removed (first kept)', **random_split_auc(dedup))])
rs.to_csv(f'{TAB}/task6d_random_split.csv', index=False)
print(rs.round(3).to_string())

# ── 6(e) fold map ───────────────────────────────────────────────────────────
gj = json.load(open(f'{DATA}/amuwo_odofin_boundary.geojson'))
fig, ax = plt.subplots(figsize=(7.5, 6))
for feat in gj['features']:
    g = feat['geometry']
    polys = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
    for poly in polys:
        ring = np.array(poly[0]); ax.plot(ring[:, 0], ring[:, 1], color='#333333', lw=1.0)
xe = np.linspace(lon.min(), lon.max(), 6); ye = np.linspace(lat.min(), lat.max(), 6)
cols = ['#2a78d6', '#e8823a', '#3a9e5c', '#8c5bd1', '#c9455a']
for r in range(5):
    for c in range(5):
        b = r * 5 + c
        if b in set(block):
            f = fold[block == b][0]
            ax.add_patch(plt.Rectangle((xe[c], ye[r]), xe[c + 1] - xe[c], ye[r + 1] - ye[r],
                                       facecolor=cols[f], alpha=0.18, edgecolor=cols[f], lw=1))
for f in range(5):
    m = fold == f
    ax.scatter(lon[m], lat[m], s=1.5, color=cols[f], label=f'Fold {f + 1} (n = {m.sum():,})')
for x in xe: ax.axvline(x, color='#888888', lw=0.4)
for yv in ye: ax.axhline(yv, color='#888888', lw=0.4)
ax.set_aspect(1 / np.cos(np.radians(lat.mean())))
ax.set_xlabel('Longitude (°E)'); ax.set_ylabel('Latitude (°N)')
km_per_deg = 111.32 * np.cos(np.radians(lat.mean()))
x0, y0 = lon.min() + 0.005, lat.min() - 0.012
ax.plot([x0, x0 + 2 / km_per_deg], [y0, y0], color='black', lw=3)
ax.text(x0 + 1 / km_per_deg, y0 + 0.003, '2 km', ha='center', fontsize=8)
ax.annotate('N', xy=(0.95, 0.95), xytext=(0.95, 0.86), xycoords='axes fraction',
            arrowprops=dict(arrowstyle='-|>', color='black'), ha='center', fontsize=10, fontweight='bold')
ax.set_ylim(lat.min() - 0.02, lat.max() + 0.01)
ax.legend(loc='lower right', fontsize=7, markerscale=5, frameon=True)
ax.set_title('Spatial cross-validation: 5 x 5 blocks over the sample extent, seed 42 (WGS 84)', fontsize=9, loc='left')
plt.tight_layout(); plt.savefig(f'{FIG}/spatial_cv_folds.png', dpi=300); plt.close()

# ── Task 7 calibration from the out-of-fold predictions of 6(a) ───────────
fig, ax = plt.subplots(figsize=(5.5, 5))
ax.plot([0, 1], [0, 1], ls='--', color='#888888', lw=1, label='Perfect calibration')
cal_rows = []
for m, c in zip(MAIN_MODELS, ['#00b894', '#257de0', '#f47230']):
    frac, mean_p = calibration_curve(y, oof[m], n_bins=10, strategy='uniform')
    b = brier_score_loss(y, oof[m])
    ax.plot(mean_p, frac, marker='o', ms=4, color=c, label=f'{m} (Brier {b:.3f})')
    cal_rows.append(dict(Model=m, Brier_out_of_fold=b))
    for mp, fr in zip(mean_p, frac):
        cal_rows.append(dict(Model=m, bin_mean_score=mp, observed_flood_fraction=fr))
ax.set_xlabel('Mean predicted score (out-of-fold, 5 x 5 blocks)'); ax.set_ylabel('Observed share of flood samples')
ax.set_title('Reliability, spatial out-of-fold predictions\nScores are relative: samples were drawn 50:50', fontsize=9, loc='left')
ax.legend(fontsize=7); ax.set_xlim(0, 1); ax.set_ylim(0, 1)
plt.tight_layout(); plt.savefig(f'{FIG}/calibration_spatial.png', dpi=300); plt.close()
pd.DataFrame(cal_rows).to_csv(f'{TAB}/task7_calibration.csv', index=False)
print(pd.DataFrame(cal_rows).dropna(subset=['Brier_out_of_fold']).round(4).to_string())
json.dump(versions(), open(f'{TAB}/versions_task6_7.json', 'w'), indent=1)
