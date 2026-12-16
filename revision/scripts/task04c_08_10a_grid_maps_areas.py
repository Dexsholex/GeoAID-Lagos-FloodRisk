"""Task 4(c) grid alignment, Task 5(c) feature ranges, Task 8 out-of-fold maps,
Task 10(a) areas.

The raw 30 m layers are not in the repository, so the aligned stack is made
by warping the committed 100 m rasters onto the topo grid (bilinear for
continuous layers, nearest for lulc). Values therefore pass through two
resampling steps; this is stated in the results."""
import json
import numpy as np
import pandas as pd
import rasterio
from rasterio.warp import reproject, Resampling
from scipy.stats import spearmanr
from sklearn.metrics import roc_auc_score
from pyproj import Geod
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from common import *

RES = f'{DATA}/resampled'
def rd(name):
    src = rasterio.open(f'{RES}/resampled_{name}_amuwo_odofin.tif')
    a = src.read().astype('float64'); a[a == -9999] = np.nan
    return a, src

topo, tsrc = rd('topo_features')
H, W, T, CRS = tsrc.height, tsrc.width, tsrc.transform, tsrc.crs

def warp(name, bands, methods):
    a, src = rd(name)
    out = np.full((len(bands), H, W), np.nan)
    for i, b in enumerate(bands):
        reproject(a[b], out[i], src_transform=src.transform, src_crs=src.crs, dst_transform=T, dst_crs=CRS,
                  resampling=methods[i], src_nodata=np.nan, dst_nodata=np.nan)
    return out

bil, nn = Resampling.bilinear, Resampling.nearest
rln = warp('rainfall_lulc_ndvi', [0, 1, 2, 3, 4], [bil, bil, bil, nn, bil])
sd = warp('soil_distance', [0, 2], [bil, bil])          # soil_permeability, distance_to_drainage
gpm = warp('gpm_antecedent_rainfall', [0], [bil])
aligned = np.concatenate([topo, rln, sd, gpm], axis=0)    # FEATURES order
valid = np.all(np.isfinite(aligned), axis=0)
prof = tsrc.profile.copy(); prof.update(count=len(FEATURES), dtype='float32', nodata=-9999, compress='deflate')
out = np.where(np.isfinite(aligned), aligned, -9999).astype('float32')
with rasterio.open(f'{RDATA}/aligned_feature_stack_100m.tif', 'w', **prof) as dst:
    dst.write(out)
    for i, f in enumerate(FEATURES): dst.set_band_description(i + 1, f)

# Published (index-stacked) stack, for comparison
rln0, _ = rd('rainfall_lulc_ndvi'); sd0, _ = rd('soil_distance'); gpm0, _ = rd('gpm_antecedent_rainfall')
pub = np.concatenate([topo, rln0, sd0[[0, 2]], gpm0[:, :H, :W]], axis=0)
valid_pub = np.all(np.isfinite(pub), axis=0)

# ── 4(c) rebuild the feature matrix from the aligned stack at the same points ──
pts = pd.read_csv(f'{DATA}/training_points_amuwo_odofin.csv')
xy = pts['.geo'].apply(lambda g: json.loads(g)['coordinates'])
plon, plat = xy.str[0].values, xy.str[1].values
r, c = rasterio.transform.rowcol(T, plon, plat)
r, c = np.array(r), np.array(c)
inside = (r >= 0) & (r < H) & (c >= 0) & (c < W)
vals = np.full((len(pts), len(FEATURES)), np.nan)
vals[inside] = aligned[:, r[inside], c[inside]].T
am = pd.DataFrame(vals, columns=FEATURES).assign(longitude=plon, latitude=plat,
                                                   flood_label=pts['flood_label'].values).dropna()
am.to_csv(f'{RDATA}/feature_matrix_aligned.csv', index=False)

def spatial_cv(d, feats_by_model):
    yv = d['flood_label'].astype(int).values
    f, _ = block_folds(d['longitude'].values, d['latitude'].values, 5, SEED)
    res = {}
    for m, feats in feats_by_model.items():
        Xd = d[feats].values
        a = [roc_auc_score(yv[f == k], fit_predict(m.split(' (')[0] if 'only' not in m else 'NDVI-only logistic',
                                                   Xd[f != k], yv[f != k], Xd[f == k])) for k in range(5)]
        res[m] = (np.mean(a), np.std(a))
    return res

orig, _ = load()
spec = {'Logistic Regression': FEATURES, 'Random Forest': FEATURES, 'XGBoost': FEATURES, 'NDVI-only logistic': ['ndvi']}
r_o, r_a = spatial_cv(orig, spec), spatial_cv(am, spec)
cmp = pd.DataFrame([dict(Model=m, AUC_original=r_o[m][0], SD_original=r_o[m][1], AUC_aligned=r_a[m][0],
                         SD_aligned=r_a[m][1], change=r_a[m][0] - r_o[m][0],
                         changes_more_than_0_005=abs(r_a[m][0] - r_o[m][0]) > 0.005) for m in spec])
cmp.to_csv(f'{TAB}/task4c_alignment_cv.csv', index=False)
align_info = dict(n_points_aligned=len(am), flood=int((am.flood_label == 1).sum()), nonflood=int((am.flood_label == 0).sum()),
                  valid_pixels_aligned=int(valid.sum()), valid_pixels_published_stack=int(valid_pub.sum()),
                  max_abs_change_in_features_at_points={})
print(cmp.round(4).to_string()); print(align_info)

# ── 5(c) feature ranges over the LGA's valid pixels (aligned stack) ────────
rows = []
for i, f in enumerate(FEATURES):
    v = aligned[i][valid]
    rows.append(dict(Feature=f, min=v.min(), q25=np.quantile(v, .25), median=np.median(v),
                     q75=np.quantile(v, .75), max=v.max(), sd=v.std(), n_pixels=v.size))
rng = pd.DataFrame(rows); rng.to_csv(f'{TAB}/task5c_feature_ranges.csv', index=False)
neg = int((aligned[0][valid] < 0).sum())
print(rng.round(3).to_string()); print('negative elevation pixels:', neg)

# ── 10(a) areas ─────────────────────────────────────────────────────────────
geod = Geod(ellps='WGS84')
rows_idx = np.arange(H)
lat_top = T.f + rows_idx * T.e; lat_bot = lat_top + T.e
px_area = np.array([abs(geod.polygon_area_perimeter([T.c, T.c + T.a, T.c + T.a, T.c],
                                                     [lt, lt, lb, lb])[0]) for lt, lb in zip(lat_top, lat_bot)])
area_grid = np.repeat(px_area[:, None], W, axis=1)           # m2 per pixel (varies only with latitude)
gj = json.load(open(f'{DATA}/amuwo_odofin_boundary.geojson'))
poly_area = 0.0
for feat in gj['features']:
    g = feat['geometry']
    polys = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
    for p in polys:
        ring = np.array(p[0]); poly_area += abs(geod.polygon_area_perimeter(ring[:, 0], ring[:, 1])[0])
        for hole in p[1:]:
            h = np.array(hole); poly_area -= abs(geod.polygon_area_perimeter(h[:, 0], h[:, 1])[0])
# pixels whose centre falls inside the LGA polygon
from matplotlib.path import Path
cx = T.c + (np.arange(W) + 0.5) * T.a; cy = T.f + (np.arange(H) + 0.5) * T.e
CX, CY = np.meshgrid(cx, cy)
inside_lga = np.zeros((H, W), bool)
for feat in gj['features']:
    g = feat['geometry']
    polys = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
    for p in polys:
        inside_lga |= Path(np.array(p[0])[:, :2]).contains_points(np.column_stack([CX.ravel(), CY.ravel()])).reshape(H, W)
areas = dict(pixel_size_deg=T.a, pixel_area_m2_min=px_area.min(), pixel_area_m2_max=px_area.max(),
             grid_cells=H * W, grid_area_km2=area_grid.sum() / 1e6,
             valid_pixels_published=int(valid_pub.sum()), valid_area_published_km2=area_grid[valid_pub].sum() / 1e6,
             valid_pixels_aligned=int(valid.sum()), valid_area_aligned_km2=area_grid[valid].sum() / 1e6,
             lga_polygon_area_km2=poly_area / 1e6, pixels_centre_in_lga=int(inside_lga.sum()),
             area_centre_in_lga_km2=area_grid[inside_lga].sum() / 1e6,
             valid_published_inside_lga=int((valid_pub & inside_lga).sum()),
             valid_published_outside_lga=int((valid_pub & ~inside_lga).sum()),
             in_lga_but_nodata_published=int((~valid_pub & inside_lga).sum()))
json.dump(areas, open(f'{TAB}/task10a_areas.json', 'w'), indent=1)
print(json.dumps(areas, indent=1))

# ── Task 8: out-of-fold susceptibility maps (LR and RF) ────────────────────
alon, alat = am['longitude'].values, am['latitude'].values
fold_pts, block_pts = block_folds(alon, alat, 5, SEED)
xe = np.linspace(alon.min(), alon.max(), 6)[1:-1]; ye = np.linspace(alat.min(), alat.max(), 6)[1:-1]
pcol, prow = np.digitize(CX, xe), np.digitize(CY, ye)
pblock = prow * 5 + pcol
fold_of = {b: fold_pts[block_pts == b][0] for b in np.unique(block_pts)}
# blocks with no sample points get the fold of the nearest populated block (block-centre distance)
centres = {b: (b % 5, b // 5) for b in range(25)}
for b in range(25):
    if b not in fold_of:
        nb = min(fold_of, key=lambda q: (centres[q][0] - centres[b][0]) ** 2 + (centres[q][1] - centres[b][1]) ** 2)
        fold_of[b] = fold_of[nb]
pfold = np.vectorize(fold_of.get)(pblock)
ya, Xa = am['flood_label'].astype(int).values, am[FEATURES].values
maps, summary = {}, []
for m in ['Logistic Regression', 'Random Forest']:
    score = np.full((H, W), np.nan)
    for k in range(5):
        sel = valid & (pfold == k)
        score[sel] = fit_predict(m, Xa[fold_pts != k], ya[fold_pts != k], aligned[:, sel].T)
    sv = score[valid]
    br = np.quantile(sv, [.25, .5, .75])
    tier = np.zeros((H, W), 'uint8'); tier[valid] = np.digitize(sv, br) + 1
    maps[m] = (score, tier)
    for t, n in zip(range(1, 5), ['Low', 'Moderate', 'High', 'Very High']):
        summary.append(dict(Model=m, Class=n, breaks=';'.join(f'{b:.4f}' for b in br),
                            pixels=int((tier == t).sum()), area_km2=area_grid[tier == t].sum() / 1e6))
    tag = 'lr' if m.startswith('Log') else 'rf'
    p2 = tsrc.profile.copy(); p2.update(count=2, dtype='float32', nodata=-9999, compress='deflate')
    with rasterio.open(f'{RDATA}/oof_susceptibility_{tag}.tif', 'w', **p2) as dst:
        dst.write(np.where(valid, score, -9999).astype('float32'), 1)
        dst.write(np.where(valid, tier.astype('float32'), -9999).astype('float32'), 2)
        dst.set_band_description(1, 'out-of-fold score'); dst.set_band_description(2, 'class 1-4 (quartiles)')
    fig, ax = plt.subplots(figsize=(7.5, 5.6))
    cm = ListedColormap(['#fef0d9', '#fdcc8a', '#fc8d59', '#d7301f'])
    ext = [T.c, T.c + W * T.a, T.f + H * T.e, T.f]
    ax.imshow(np.where(valid, tier, np.nan), cmap=cm, vmin=0.5, vmax=4.5, extent=ext, interpolation='nearest')
    for feat in gj['features']:
        g = feat['geometry']
        for p in (g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]):
            ring = np.array(p[0]); ax.plot(ring[:, 0], ring[:, 1], color='#222222', lw=0.8)
    ax.set_aspect(1 / np.cos(np.radians(CY.mean())))
    ax.grid(color='#999999', lw=0.3, ls=':'); ax.set_xlabel('Longitude (°E)'); ax.set_ylabel('Latitude (°N)')
    kmd = 111.32 * np.cos(np.radians(CY.mean())); x0, y0 = ext[0] + 0.01, ext[2] + 0.008
    ax.plot([x0, x0 + 2 / kmd], [y0, y0], color='black', lw=3); ax.text(x0 + 1 / kmd, y0 + 0.003, '2 km', ha='center', fontsize=8)
    ax.annotate('N', xy=(0.95, 0.95), xytext=(0.95, 0.85), xycoords='axes fraction',
                arrowprops=dict(arrowstyle='-|>', color='black'), ha='center', fontweight='bold')
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color=cm.colors[i], label=n) for i, n in enumerate(['Low', 'Moderate', 'High', 'Very High'])],
              loc='upper left', bbox_to_anchor=(1.01, 1), borderaxespad=0, fontsize=7, title='Relative susceptibility (quartiles)', title_fontsize=7)
    ax.set_title(f'{m}: out-of-fold susceptibility, 5 x 5 spatial blocks (CRS: WGS 84, EPSG:4326, 100 m)', fontsize=8.5, loc='left')
    plt.tight_layout(); plt.savefig(f'{FIG}/oof_susceptibility_{tag}.png', dpi=300, bbox_inches='tight'); plt.close()
s_lr, t_lr = maps['Logistic Regression']; s_rf, t_rf = maps['Random Forest']
agree = dict(spearman_rho=spearmanr(s_lr[valid], s_rf[valid]).statistic,
             same_class_pct=100 * (t_lr[valid] == t_rf[valid]).mean(),
             unpopulated_blocks_assigned_by_nearest=sorted(set(range(25)) - set(np.unique(block_pts).tolist())))
pd.DataFrame(summary).to_csv(f'{TAB}/task8_oof_classes.csv', index=False)
json.dump({k: (float(v) if not isinstance(v, list) else v) for k, v in agree.items()},
          open(f'{TAB}/task8_agreement.json', 'w'), indent=1)
print(pd.DataFrame(summary).round(3).to_string()); print(agree)
np.save(f'{RDATA}/_valid_mask.npy', valid)
