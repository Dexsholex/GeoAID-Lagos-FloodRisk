"""Task 1 (flood inventory documentation and per-event figures) and Task 2
(label sensitivity: 1.5 dB, 3.0 dB, leave-one-event-out)."""
import io, json, os
from matplotlib.colors import ListedColormap
RUN_T1 = os.environ.get('RUN_T1', '1') == '1'   # Task 1 outputs (table, figures)
import numpy as np
import pandas as pd
import rasterio
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.metrics import roc_auc_score
from ee_common import *
from common import (FEATURES, MAIN_MODELS, SEED, DATA, FIG, TAB, RDATA, block_folds, fit_predict)

# ── Task 1 ─────────────────────────────────────────────────────────────────
rows, per_event, otsu_t = [], {}, {}
for k, ev in EVENTS.items():
    pre_c, post_c, pre, post, diff = event_images(k)
    t = otsu(diff); otsu_t[k] = t
    fm = flood_map(diff, t, 2.0)
    floor_only = diff.gt(2.0).clip(geom)
    n = count(fm)['flood']; n_floor = count(floor_only.rename('flood'))['flood']
    per_event[k] = (pre, post, diff)
    def scenes(c):
        info = c.toList(50).getInfo()
        return [(i['id'].split('/')[-1], i['properties']['system:time_start'], i['properties']['orbitProperties_pass'],
                 i['properties'].get('relativeOrbitNumber_start'), '+'.join(i['properties']['transmitterReceiverPolarisation']))
                for i in info]
    pre_s, post_s = scenes(pre_c), scenes(post_c)
    fmt = lambda s: '; '.join(f"{sid} ({pd.to_datetime(ts, unit='ms'):%Y-%m-%d}, {p[:4]} rel. orbit {ro})" for sid, ts, p, ro, _ in s)
    rows.append({'Event': ev[4], 'Flood date(s)': ev[5], 'Date source (methods_log)': ev[6],
                 'Pre window': f'{ev[0]} to {ev[1]}', 'Pre-event scenes': fmt(pre_s),
                 'Post window': f'{ev[2]} to {ev[3]}', 'Post-event scenes': fmt(post_s),
                 'Orbit(s)': ', '.join(sorted({f'{p} {ro}' for _, _, p, ro, _ in pre_s + post_s})),
                 'Polarisation available / used': f"{', '.join(sorted({pol for *_, pol in pre_s + post_s}))} / VV",
                 'Speckle filter': '3x3 focal mean in linear power (boxcar), median composite per window first',
                 'Otsu threshold (dB)': round(t, 4), 'Applied threshold': '2.0 dB floor (binding: Otsu < 2.0)',
                 'Flood pixels (Otsu AND 2 dB)': int(round(n)), 'Flood pixels (2 dB alone)': int(round(n_floor)),
                 'Floor binding for every pixel': abs(n - n_floor) < 0.5})
    print(rows[-1]['Event'], round(t, 4), round(n), round(n_floor), flush=True)
if RUN_T1: pd.DataFrame(rows).to_csv(f'{TAB}/task1_events.csv', index=False)

maps20 = {k: flood_map(per_event[k][2], otsu_t[k], 2.0) for k in EVENTS}
comp20 = composite(list(maps20.values()))
n20 = count(comp20)['flood_label']
proj = comp20.projection().getInfo()
t1_extra = dict(final_flood_pixels=n20, combination='union (pixel maximum) of the four event maps',
                label_raster_scale_m=SCALE, label_raster_crs='EPSG:4326 (Earth Engine default for this export at 30 m)',
                composite_native_projection=proj.get('crs'),
                worldcover_kept={str(k): v for k, v in WC_KEPT.items()},
                worldcover_excluded={'20': 'Shrubland', '70': 'Snow and ice', '80': 'Permanent water bodies',
                                     '90': 'Herbaceous wetland', '95': 'Mangroves', '100': 'Moss and lichen'},
                jrc_rule='JRC/GSW1_4 occurrence.unmask(0).lt(5)', worldcover='ESA/WorldCover/v200 (2021)')
if RUN_T1: json.dump(t1_extra, open(f'{TAB}/task1_inventory_notes.json', 'w'), indent=1)

# per-event figures: arrays at 30 m over the LGA bounding box
bb = geom.bounds().getInfo()['coordinates'][0]
xmin, ymin = min(p[0] for p in bb), min(p[1] for p in bb); xmax, ymax = max(p[0] for p in bb), max(p[1] for p in bb)
deg = 30 / 111320
W, H = int((xmax - xmin) / deg), int((ymax - ymin) / deg)
def pixels(img):
    req = dict(expression=img.unmask(-9999).toFloat(), fileFormat='NPY',
               grid=dict(dimensions=dict(width=W, height=H), crsCode='EPSG:4326',
                         affineTransform=dict(scaleX=deg, shearX=0, translateX=xmin, shearY=0, scaleY=-deg, translateY=ymax)))
    a = np.load(io.BytesIO(ee.data.computePixels(req)))
    a = a[a.dtype.names[0]] if a.dtype.names else a
    return np.where(a == -9999, np.nan, a)
gj = json.load(open(f'{DATA}/amuwo_odofin_boundary.geojson'))
def outline(ax):
    for f in gj['features']:
        g = f['geometry']
        for p in (g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]):
            r = np.array(p[0]); ax.plot(r[:, 0], r[:, 1], color='black', lw=0.6)
ext = [xmin, xmin + W * deg, ymax - H * deg, ymax]
for k in (EVENTS if RUN_T1 else []):
    pre, post, _ = per_event[k]
    raw_pre = speckle(s1(*EVENTS[k][0:2]).median().clip(geom).rename('VV'))
    raw_post = speckle(s1(*EVENTS[k][2:4]).median().clip(geom).rename('VV'))
    A, B, F = pixels(raw_pre), pixels(raw_post), pixels(maps20[k].selfMask())
    fig, axs = plt.subplots(1, 3, figsize=(13, 4.4))
    for ax, arr, ttl in [(axs[0], A, f'Pre-event VV ({EVENTS[k][0]} to {EVENTS[k][1]})'),
                         (axs[1], B, f'Post-event VV ({EVENTS[k][2]} to {EVENTS[k][3]})')]:
        im = ax.imshow(arr, cmap='gray', vmin=-22, vmax=2, extent=ext); ax.set_title(ttl, fontsize=8, loc='left')
        plt.colorbar(im, ax=ax, fraction=0.035, label='σ⁰ VV (dB), 3x3 mean')
    axs[2].imshow(np.where(np.isfinite(A), 0.92, np.nan), cmap='gray', vmin=0, vmax=1, extent=ext)
    axs[2].imshow(np.where(F == 1, 1, np.nan), cmap=ListedColormap(['#0b3d91']), vmin=0, vmax=1, extent=ext, interpolation='nearest')
    n_ee = int(rows[k - 1]['Flood pixels (Otsu AND 2 dB)'])
    axs[2].set_title(f'Flood pixels: {n_ee:,} (2.0 dB floor, eligible land; Earth Engine count at 30 m)', fontsize=8, loc='left')
    for ax in axs:
        outline(ax); ax.set_aspect(1 / np.cos(np.radians(6.46))); ax.tick_params(labelsize=6)
        ax.set_xlabel('Longitude (°E)', fontsize=7)
    axs[0].set_ylabel('Latitude (°N)', fontsize=7)
    kmd = 111.32 * np.cos(np.radians(6.46)); x0, y0 = xmin + 0.01, ymin + 0.006
    axs[2].plot([x0, x0 + 2 / kmd], [y0, y0], color='black', lw=3); axs[2].text(x0 + 1 / kmd, y0 + 0.003, '2 km', ha='center', fontsize=7)
    axs[2].annotate('N', xy=(0.93, 0.95), xytext=(0.93, 0.84), xycoords='axes fraction',
                    arrowprops=dict(arrowstyle='-|>'), ha='center', fontweight='bold')
    fig.suptitle(f'{EVENTS[k][4]}: Sentinel-1 GRD IW, WGS 84, 30 m', fontsize=9, x=0.01, ha='left')
    plt.tight_layout(); plt.savefig(f'{FIG}/sar_event_{k}.png', dpi=300, bbox_inches='tight'); plt.close()

if os.environ.get('RUN_T2', '1') != '1':
    raise SystemExit   # figures only
# ── Task 2: label sensitivity ──────────────────────────────────────────────
VARIANTS = {'Baseline 2.0 dB (published)': (2.0, [1, 2, 3, 4]),
            '(a) 1.5 dB': (1.5, [1, 2, 3, 4]), '(b) 3.0 dB': (3.0, [1, 2, 3, 4]),
            '(c) drop event 1 (2017)': (2.0, [2, 3, 4]), '(c) drop event 2 (2020)': (2.0, [1, 3, 4]),
            '(c) drop event 3 (2021)': (2.0, [1, 2, 4]), '(c) drop event 4 (2022)': (2.0, [1, 2, 3])}
GROUPS = {'topo_features': FEATURES[:6], 'rainfall_lulc_ndvi': FEATURES[6:11],
          'soil_distance': ['soil_permeability', 'distance_to_river', 'distance_to_drainage'],
          'gpm_antecedent_rainfall': ['gpm_antecedent_rainfall']}
def features_at(points):
    d = pd.DataFrame(points, columns=['longitude', 'latitude', 'flood_label'])
    xy = list(zip(d.longitude, d.latitude))
    for g, bands in GROUPS.items():
        with rasterio.open(f'{DATA}/resampled/resampled_{g}_amuwo_odofin.tif') as src:
            v = np.array([s.filled(np.nan) for s in src.sample(xy, masked=True)], dtype='float64')
        v[v == -9999] = np.nan; d[bands] = v
    return d.dropna()

base = comp20.eq(1).unmask(0)
rows = []
for name, (floor, evs) in VARIANTS.items():
    comp = composite([flood_map(per_event[k][2], otsu_t[k], floor) for k in evs])
    npx = count(comp)['flood_label']
    v1 = comp.eq(1).unmask(0)
    inter = count(v1.And(base).rename('x'))['x']; union = count(v1.Or(base).rename('x'))['x']
    d = features_at(sample_points(comp))
    d.to_csv(f'{RDATA}/task2_points_{name.split(" ")[0].strip("()")}_{name.split(" ")[-1].strip("()")}.csv', index=False)
    y = d['flood_label'].astype(int).values
    f, _ = block_folds(d['longitude'].values, d['latitude'].values, 5, SEED)
    r = dict(Variant=name, flood_pixels=int(round(npx)), jaccard_vs_2dB=inter / union,
             n_samples=len(d), n_flood=int(y.sum()), n_nonflood=int((y == 0).sum()))
    for m in MAIN_MODELS + ['NDVI-only logistic']:
        X = d[['ndvi']].values if m.startswith('NDVI') else d[FEATURES].values
        a = [roc_auc_score(y[f == k], fit_predict(m, X[f != k], y[f != k], X[f == k])) for k in range(5)]
        r[f'{m} AUC'] = np.mean(a); r[f'{m} SD'] = np.std(a)
    rows.append(r); print(r, flush=True)
pd.DataFrame(rows).to_csv(f'{TAB}/task2_label_sensitivity.csv', index=False)
