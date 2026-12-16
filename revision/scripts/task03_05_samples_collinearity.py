"""Task 3 (sample flow) and Task 5 (a, b): collinearity and feature ablation."""
import json
import numpy as np
import pandas as pd
import rasterio
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.metrics import roc_auc_score
from statsmodels.stats.outliers_influence import variance_inflation_factor
from statsmodels.tools import add_constant
from common import *

# ── Task 3: sample flow, re-created from the committed points and rasters ──
pts = pd.read_csv(f'{DATA}/training_points_amuwo_odofin.csv')
xy = pts['.geo'].apply(lambda g: json.loads(g)['coordinates'])
pts['longitude'] = xy.str[0]; pts['latitude'] = xy.str[1]
coords = list(zip(pts['longitude'], pts['latitude']))
GROUPS = {'topo_features': ['elevation', 'slope', 'aspect', 'flow_accumulation', 'twi', 'curvature'],
          'rainfall_lulc_ndvi': ['mean_annual_rainfall', 'mean_rainy_days', 'extreme_rain_freq', 'lulc', 'ndvi'],
          'soil_distance': ['soil_permeability', 'distance_to_river', 'distance_to_drainage'],
          'gpm_antecedent_rainfall': ['gpm_antecedent_rainfall']}
for g, bands in GROUPS.items():
    with rasterio.open(f'{DATA}/resampled/resampled_{g}_amuwo_odofin.tif') as src:
        v = np.array([s.filled(np.nan) for s in src.sample(coords, masked=True)], dtype='float64')
    v[v == -9999] = np.nan
    pts[bands] = v
allcols = sum(GROUPS.values(), [])
fm, _ = load()
kept = pts.dropna(subset=allcols)
same = np.allclose(kept[FEATURES].values, fm[FEATURES].values, equal_nan=False) and len(kept) == len(fm)

def miss(cols): return pts[cols].isna().any(axis=1)
flow = [dict(Step='Flood pixels in the label raster (30 m)', Flood=10208, Non_flood=np.nan,
             Note='Union of four events; eligible non-flood pixels are the rest of the land mask')]
flow.append(dict(Step='Sampled points (stratifiedSample, 30 m, seed 42)', Flood=int((pts.flood_label == 1).sum()),
                 Non_flood=int((pts.flood_label == 0).sum()),
                 Note='One point per selected 30 m pixel; no minimum spacing; both classes from eligible land only'))
reasons = {}
order = [('Topographic layers NoData (SRTM-derived, 100 m)', GROUPS['topo_features']),
         ('Soil permeability NoData', ['soil_permeability']),
         ('GPM antecedent rainfall NoData (raster edge)', ['gpm_antecedent_rainfall']),
         ('Distance layers NoData', ['distance_to_river', 'distance_to_drainage']),
         ('CHIRPS rainfall NoData', ['mean_annual_rainfall', 'mean_rainy_days', 'extreme_rain_freq'])]
assigned = np.zeros(len(pts), bool)
for label, cols in order:
    m = miss(cols).values & ~assigned
    assigned |= m
    flow.append(dict(Step=f'Removed: {label} (first matching reason)', Flood=-int((m & (pts.flood_label == 1)).sum()),
                     Non_flood=-int((m & (pts.flood_label == 0)).sum()),
                     Note=f'{int(miss(cols).sum())} points have NoData here in total, some also elsewhere'))
flow.append(dict(Step='Final feature matrix', Flood=int((kept.flood_label == 1).sum()),
                 Non_flood=int((kept.flood_label == 0).sum()),
                 Note=f'Identical to data/feature_matrix.csv: {same}'))
from sklearn.model_selection import train_test_split
ytr, yte = train_test_split(fm['flood_label'], test_size=0.30, stratify=fm['flood_label'], random_state=SEED)
flow.append(dict(Step='Random split: train (70%)', Flood=int((ytr == 1).sum()), Non_flood=int((ytr == 0).sum()), Note='stratified, seed 42'))
flow.append(dict(Step='Random split: test (30%)', Flood=int((yte == 1).sum()), Non_flood=int((yte == 0).sum()), Note='stratified, seed 42'))
flow = pd.DataFrame(flow)
dup = fm.duplicated(subset=FEATURES, keep=False)
groups = fm.groupby(FEATURES)['flood_label'].nunique()
extra = dict(distinct_vectors=int(fm[FEATURES].drop_duplicates().shape[0]),
             share_with_duplicate_pct=100 * dup.mean(),
             groups_with_both_labels=int((groups == 2).sum()),
             unassigned_removed=int(len(pts) - len(kept) - assigned.sum()))
flow.to_csv(f'{TAB}/task3_sample_flow.csv', index=False)
json.dump(extra, open(f'{TAB}/task3_duplicates.json', 'w'), indent=1)
print(flow.to_string()); print(extra)

# ── Task 5(a): VIF and Spearman ────────────────────────────────────────────
def uncentred_vif(A, i):
    # NB06 (statsmodels 0.14) regressed each feature on the others with no
    # intercept, giving an uncentred R2 and inflated VIFs. Shown for comparison.
    xi, o = A[:, i], np.delete(A, i, 1)
    r = xi - o @ np.linalg.lstsq(o, xi, rcond=None)[0]
    return 1 / (r @ r / (xi @ xi))

X = fm[FEATURES]
Xc = add_constant(X)
vif = pd.DataFrame({'Feature': FEATURES,
                    'VIF_with_intercept': [variance_inflation_factor(Xc.values, i + 1) for i in range(len(FEATURES))],
                    'VIF_no_intercept_as_NB06': [uncentred_vif(X.values, i) for i in range(len(FEATURES))]}) \
        .sort_values('VIF_with_intercept', ascending=False)
vif.to_csv(f'{TAB}/task5a_vif.csv', index=False)
rho = X.corr(method='spearman')
pairs = [(a, b, rho.loc[a, b]) for i, a in enumerate(FEATURES) for b in FEATURES[i + 1:] if abs(rho.loc[a, b]) >= 0.7]
pd.DataFrame(pairs, columns=['Feature_1', 'Feature_2', 'Spearman_rho']).to_csv(f'{TAB}/task5a_high_rho_pairs.csv', index=False)
rho.to_csv(f'{TAB}/task5a_spearman_matrix.csv')
fig, ax = plt.subplots(figsize=(8, 7))
im = ax.imshow(rho.values, cmap='RdBu_r', vmin=-1, vmax=1)
ax.set_xticks(range(len(FEATURES))); ax.set_xticklabels(FEATURES, rotation=60, ha='right', fontsize=7)
ax.set_yticks(range(len(FEATURES))); ax.set_yticklabels(FEATURES, fontsize=7)
for i in range(len(FEATURES)):
    for j in range(len(FEATURES)):
        ax.text(j, i, f'{rho.values[i, j]:.2f}', ha='center', va='center', fontsize=5.5,
                color='white' if abs(rho.values[i, j]) > 0.6 else 'black')
plt.colorbar(im, ax=ax, fraction=0.04, label='Spearman ρ')
ax.set_title(f'Spearman correlation of the 14 features (n = {len(fm):,} samples)', fontsize=9, loc='left')
plt.tight_layout(); plt.savefig(f'{FIG}/correlation_spearman.png', dpi=300); plt.close()
print(vif.round(2).to_string()); print(pairs)

# ── Task 5(b): feature-set ablation under 5x5 spatial CV ───────────────────
y = fm['flood_label'].astype(int).values
fold, _ = block_folds(fm['longitude'].values, fm['latitude'].values, 5, SEED)
SETS = {'All 14': FEATURES,
        'Without rainfall (4)': [f for f in FEATURES if f not in RAINFALL],
        'Without flow_accumulation': [f for f in FEATURES if f != 'flow_accumulation'],
        'Topography only (6)': TOPO,
        'NDVI only': ['ndvi'],
        'NDVI + elevation + distance_to_drainage': ['ndvi', 'elevation', 'distance_to_drainage']}
rows = []
for sname, feats in SETS.items():
    Xf = fm[feats].values
    for m in MAIN_MODELS:
        a = [roc_auc_score(y[fold == k], fit_predict(m, Xf[fold != k], y[fold != k], Xf[fold == k])) for k in range(5)]
        rows.append(dict(Feature_set=sname, n_features=len(feats), Model=m,
                         AUC_mean=np.mean(a), AUC_sd=np.std(a)))
abl = pd.DataFrame(rows)
abl.to_csv(f'{TAB}/task5b_ablation.csv', index=False)
print(abl.pivot(index='Feature_set', columns='Model', values='AUC_mean').round(3).to_string())
