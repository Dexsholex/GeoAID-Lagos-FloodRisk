"""Task 9: LR coefficients and linear SHAP, RF TreeSHAP (flood class), the Fig. 4
local cell, and the wetland check."""
import json
import numpy as np
import pandas as pd
import joblib
import rasterio
import shap
import statsmodels.api as sm
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from common import *

df, y = load()
X = df[FEATURES]

# ── 9(a) LR: standardised coefficients with 95% CI, full data ──────────────
Z = pd.DataFrame(StandardScaler().fit_transform(X), columns=FEATURES)
logit = sm.Logit(y, sm.add_constant(Z)).fit(disp=0)
ci = logit.conf_int()
coef = pd.DataFrame({'Feature': ['const'] + FEATURES, 'coef_per_SD': logit.params.values,
                     'CI95_low': ci[0].values, 'CI95_high': ci[1].values, 'p_value': logit.pvalues.values,
                     'odds_ratio_per_SD': np.exp(logit.params.values)})
coef.to_csv(f'{TAB}/task9a_lr_coefficients.csv', index=False)
print(coef.round(4).to_string())
lr = make_model('Logistic Regression', y).fit(Z, y)
lsv = shap.LinearExplainer(lr, Z).shap_values(Z)
plt.figure(); shap.summary_plot(lsv, Z, feature_names=FEATURES, show=False, plot_size=(8, 6))
plt.title('Logistic Regression: linear SHAP (log-odds of flood class), standardised features, n = 8,839', fontsize=8, loc='left')
plt.tight_layout(); plt.savefig(f'{FIG}/shap_lr_beeswarm.png', dpi=300); plt.close()

# ── 9(b) RF TreeSHAP on the flood class, committed model, NB08 test set ────
rf = joblib.load(f'{ROOT}/models/random_forest.pkl')
Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.30, stratify=y, random_state=SEED)
expl = shap.TreeExplainer(rf)
sv = expl.shap_values(Xte)
sv1 = sv[:, :, 1] if np.ndim(sv) == 3 else (sv[1] if isinstance(sv, list) else sv)
base1 = np.atleast_1d(expl.expected_value)[1]
plt.figure(); shap.summary_plot(sv1, Xte, feature_names=FEATURES, show=False, plot_size=(8, 6))
plt.title('Random Forest (models/random_forest.pkl): TreeSHAP of P(flood), class 1, test set n = 2,652', fontsize=8, loc='left')
plt.tight_layout(); plt.savefig(f'{FIG}/shap_rf_beeswarm_flood_class.png', dpi=300); plt.close()
rf_imp = pd.DataFrame({'Feature': FEATURES, 'mean_abs_SHAP_flood_class': np.abs(sv1).mean(0)}) \
           .sort_values('mean_abs_SHAP_flood_class', ascending=False)
rf_imp.to_csv(f'{TAB}/task9b_rf_shap_importance.csv', index=False)

# ── 9(c) the Fig. 4 cell ───────────────────────────────────────────────────
p_te = rf.predict_proba(Xte)[:, 1]
i = int(np.argmax(p_te)); idx = Xte.index[i]
lon0, lat0 = df.loc[idx, 'longitude'], df.loc[idx, 'latitude']
def at(path, band=1):
    with rasterio.open(path) as s:
        return float(next(s.sample([(lon0, lat0)], indexes=band))[0])
cell = dict(sample_row=int(idx), longitude=lon0, latitude=lat0, label=int(y[idx]),
            rf_score_at_sample=float(p_te[i]), base_value=float(base1),
            published_map_probability=at(f'{ROOT}/outputs/flood_probability_map.tif'),
            published_map_tier=at(f'{ROOT}/outputs/flood_risk_tiers.tif'),
            oof_rf_score=at(f'{RDATA}/oof_susceptibility_rf.tif', 1), oof_rf_class=at(f'{RDATA}/oof_susceptibility_rf.tif', 2),
            oof_lr_score=at(f'{RDATA}/oof_susceptibility_lr.tif', 1), oof_lr_class=at(f'{RDATA}/oof_susceptibility_lr.tif', 2),
            shap_contributions={f: float(v) for f, v in zip(FEATURES, sv1[i])},
            note='Selected as in NB08: highest RF score among random-split test points. The score at the point uses the '
                 "point's own features; the published map pixel uses index-stacked rasters (offset grids), so they differ.")
json.dump(cell, open(f'{TAB}/task9c_fig4_cell.json', 'w'), indent=1)
print({k: v for k, v in cell.items() if k != 'shap_contributions'})
with rasterio.open(f'{RDATA}/oof_susceptibility_rf.tif') as s:
    tier = s.read(2); T = s.transform; tier = np.where(tier == -9999, np.nan, tier)
fig, ax = plt.subplots(figsize=(7, 5.3))
ext = [T.c, T.c + tier.shape[1] * T.a, T.f + tier.shape[0] * T.e, T.f]
ax.imshow(tier, cmap=ListedColormap(['#fef0d9', '#fdcc8a', '#fc8d59', '#d7301f']), vmin=.5, vmax=4.5, extent=ext, interpolation='nearest')
ax.scatter([lon0], [lat0], s=120, facecolors='none', edgecolors='#1f3fbf', linewidths=2)
ax.annotate(f'Fig. 4 cell ({lon0:.4f} E, {lat0:.4f} N)\npublished tier {cell["published_map_tier"]:.0f}, OOF RF class {cell["oof_rf_class"]:.0f}',
            (lon0, lat0), xytext=(3.245, 6.409), textcoords='data', fontsize=7, color='#1f3fbf',
            bbox=dict(boxstyle='round,pad=0.3', fc='white', ec='#1f3fbf', lw=0.6), arrowprops=dict(arrowstyle='-', color='#1f3fbf', lw=0.8))
ax.set_aspect(1 / np.cos(np.radians(lat0))); ax.grid(lw=.3, ls=':')
ax.set_xlabel('Longitude (°E)'); ax.set_ylabel('Latitude (°N)')
ax.set_title('Location of the locally explained cell on the out-of-fold RF map (EPSG:4326)', fontsize=8, loc='left')
plt.tight_layout(); plt.savefig(f'{FIG}/fig4_cell_location.png', dpi=300); plt.close()

# ── 9(d) wetland check ─────────────────────────────────────────────────────
with rasterio.open(f'{RDATA}/aligned_feature_stack_100m.tif') as s:
    lulc = s.read(FEATURES.index('lulc') + 1); ndvi = s.read(FEATURES.index('ndvi') + 1)
with rasterio.open(f'{ROOT}/outputs/flood_risk_tiers.tif') as s:
    pub = s.read(1)
rows = []
for name, path in [('OOF Random Forest', f'{RDATA}/oof_susceptibility_rf.tif'),
                   ('OOF Logistic Regression', f'{RDATA}/oof_susceptibility_lr.tif'), ('Published map', None)]:
    if path:
        with rasterio.open(path) as s: t = s.read(2)
        nd = ndvi
    else:
        t = pub; nd = ndvi
    vh = t == 4; valid = t >= 1
    wet = np.isin(lulc, [90, 95])
    rows.append(dict(Map=name, very_high_pixels=int(vh.sum()),
                     very_high_in_wetland_or_mangrove_pct=100 * (vh & wet).sum() / vh.sum(),
                     share_of_valid_in_wetland_or_mangrove_pct=100 * (valid & wet).sum() / valid.sum(),
                     mean_ndvi_very_high_wetland=float(nd[vh & wet].mean()) if (vh & wet).any() else np.nan,
                     mean_ndvi_rest_of_valid=float(nd[valid & ~(vh & wet)].mean())))
wd = pd.DataFrame(rows); wd.to_csv(f'{TAB}/task9d_wetland.csv', index=False)
print(wd.round(3).to_string())
