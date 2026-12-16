"""Build the static data for the web dashboard (site/data).

Run once, or whenever the model outputs change. It needs Earth Engine
(population and the four SAR flood maps), so it runs on your machine, not in
the scheduled GitHub workflow. The live rainfall feed is pipeline/update_live.py.

The map is the Logistic Regression out-of-fold map used in the revised paper
(revision/data/oof_susceptibility_lr.tif: every cell scored by a model that
never saw its spatial block; classes are quartiles). Each cell also gets its
three strongest factors from a Logistic Regression fitted on all samples of the
aligned stack (coefficient x standardised value).

Inputs: revision/data/oof_susceptibility_{lr,rf}.tif, aligned_feature_stack_100m.tif,
feature_matrix_aligned.csv,
outputs/*_risk_exposure.csv (OSM facilities), revision/tables (event rainfall,
SAR thresholds, metrics), OpenStreetMap place names (Overpass).
"""
import io, json, os, shutil, sys, datetime
import numpy as np
import pandas as pd
import rasterio
import requests
from PIL import Image
from rasterio.features import geometry_mask
from rasterio.warp import reproject, Resampling
from shapely.geometry import shape, Point, mapping, MultiPoint
from shapely.ops import voronoi_diagram

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'site', 'data'); os.makedirs(f'{OUT}/downloads', exist_ok=True)
sys.path.insert(0, os.path.join(ROOT, 'revision', 'scripts'))
from ee_common import ee, flood_map, event_images, EVENTS  # noqa: E402

TIER_RGB = {1: (254, 240, 217), 2: (253, 204, 138), 3: (252, 141, 89), 4: (215, 48, 31)}
NAMES = {1: 'Low', 2: 'Moderate', 3: 'High', 4: 'Very High'}

# ── base grid ──────────────────────────────────────────────────────────────
oof = {}
for m in ('lr', 'rf'):
    with rasterio.open(f'{ROOT}/revision/data/oof_susceptibility_{m}.tif') as s:
        c = s.read(2); oof[m] = np.where(c < 0, 0, c).astype(int)
        if m == 'lr':
            prob = s.read(1).astype(float); T = s.transform; H, W = c.shape
tier = oof['lr']

# ── why each cell got its score: LR contributions (coefficient x z-score) ──
from common import FEATURES, make_model  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402
fm_ = pd.read_csv(f'{ROOT}/revision/data/feature_matrix_aligned.csv')
sc = StandardScaler().fit(fm_[FEATURES].values)
lr_full = make_model('Logistic Regression', fm_.flood_label.values).fit(sc.transform(fm_[FEATURES].values), fm_.flood_label.values)
coef = lr_full.coef_[0]
with rasterio.open(f'{ROOT}/revision/data/aligned_feature_stack_100m.tif') as s:
    stack = s.read().astype(float); stack[stack == s.nodata] = np.nan
    assert list(s.descriptions) == FEATURES
z = (stack.reshape(len(FEATURES), -1).T - sc.mean_) / sc.scale_          # cells x features
contrib = z * coef
top3 = np.argsort(-np.abs(np.nan_to_num(contrib)), axis=1)[:, :3]
why = np.zeros((H * W, 3), int)
for j in range(3):
    idx = top3[:, j]; zz = z[np.arange(len(idx)), idx]
    why[:, j] = (idx + 1) * np.where(zz >= 0, 1, -1)                     # signed: value above/below LGA sample mean
west, north = T.c, T.f; east, south = west + W * T.a, north + H * T.e
coords = [[west, north], [east, north], [east, south], [west, south]]
gj = json.load(open(f'{ROOT}/data/amuwo_odofin_boundary.geojson'))
lga = shape(gj['features'][0]['geometry'])
in_lga = ~geometry_mask([lga], out_shape=(H, W), transform=T)
valid = (tier >= 1) & in_lga
# the two out-of-fold models agree when their classes differ by at most one step
agree = (np.abs(oof['lr'] - oof['rf']) <= 1) & (oof['lr'] > 0) & (oof['rf'] > 0)
same = (oof['lr'] == oof['rf']) & (oof['lr'] > 0)

def png(rgba, name):
    Image.fromarray(rgba, 'RGBA').save(f'{OUT}/{name}', optimize=True)

rgba = np.zeros((H, W, 4), np.uint8)
for k, c in TIER_RGB.items():
    rgba[(tier == k) & in_lga] = (*c, 255)
png(rgba, 'risk_tiers.png')
unc = np.zeros((H, W, 4), np.uint8)
unc[valid & (oof['lr'] > 0) & ~agree] = (40, 40, 60, 255)       # models disagree by 2+ classes
unc[valid & (oof['lr'] > 0) & agree & ~same] = (40, 40, 60, 110)  # one class apart
png(unc, 'model_disagreement.png')

# ── population (WorldPop 2020, summed onto the grid) ───────────────────────
wp = ee.ImageCollection("WorldPop/GP/100m/pop").filter(ee.Filter.eq('country', 'NGA')) \
       .filter(ee.Filter.eq('year', 2020)).first().select(0)
pr = wp.projection().getInfo()['transform']; sx, sy = pr[0], pr[4]
x0 = pr[2] + round((west - 0.01 - pr[2]) / sx) * sx; y1 = pr[5] + round((north + 0.01 - pr[5]) / sy) * sy
nx, ny = int((east - west + 0.02) / sx) + 1, int((north - south + 0.02) / -sy) + 1
a = np.load(io.BytesIO(ee.data.computePixels(dict(expression=wp.unmask(0).toFloat(), fileFormat='NPY',
        grid=dict(dimensions=dict(width=nx, height=ny), crsCode='EPSG:4326',
                  affineTransform=dict(scaleX=sx, shearX=0, translateX=x0, shearY=0, scaleY=sy, translateY=y1))))))
a = a[a.dtype.names[0]] if a.dtype.names else a
pop = np.zeros((H, W))
reproject(a.astype('float64'), pop, src_transform=rasterio.Affine(sx, 0, x0, 0, sy, y1), src_crs='EPSG:4326',
          dst_transform=T, dst_crs='EPSG:4326', resampling=Resampling.sum)
pop = np.where(in_lga, pop, 0)

# ── areas: nearest OpenStreetMap place name ────────────────────────────────
CACHE = f'{ROOT}/pipeline/osm_places.json'   # OSM place nodes, saved so rebuilds do not depend on Overpass
if not os.path.exists(CACHE):
    b = lga.bounds
    q = (f'[out:json][timeout:60];node[place~"suburb|neighbourhood|quarter|town|village"]'
         f'({b[1]-.01},{b[0]-.01},{b[3]+.01},{b[2]+.01});out;')
    for attempt in range(6):
        r = requests.post('https://overpass-api.de/api/interpreter', data={'data': q},
                          headers={'User-Agent': 'GeoAID-dashboard-build/1.0'}, timeout=180)
        if r.ok and r.text.lstrip().startswith('{'):
            break
        import time; time.sleep(20)
    json.dump(dict(query_utc=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M'),
                   licence='OpenStreetMap contributors, ODbL', elements=r.json()['elements']), open(CACHE, 'w'), indent=1)
els = json.load(open(CACHE))['elements']
places = [(e['tags']['name'], e['lon'], e['lat']) for e in els
          if 'name' in e['tags'] and lga.contains(Point(e['lon'], e['lat']))]
places.sort()
cells = voronoi_diagram(MultiPoint([Point(p[1], p[2]) for p in places]), envelope=lga.buffer(0.05))
areas = []
for name, lon, lat in places:
    poly = next(c for c in cells.geoms if c.contains(Point(lon, lat))).intersection(lga)
    areas.append((name, lon, lat, poly))
area_id = np.full((H, W), -1)
for i, (_, _, _, poly) in enumerate(areas):
    area_id[~geometry_mask([poly], out_shape=(H, W), transform=T) & in_lga] = i

fac = {}
for cat in ('schools', 'health'):
    d = pd.read_csv(f'{ROOT}/outputs/{cat}_risk_exposure.csv')
    r, c = rasterio.transform.rowcol(T, d.longitude.values, d.latitude.values)
    d['area'] = area_id[np.clip(r, 0, H - 1), np.clip(c, 0, W - 1)]
    d['tier'] = tier[np.clip(r, 0, H - 1), np.clip(c, 0, W - 1)]
    fac[cat] = d
feats = []
for i, (name, lon, lat, poly) in enumerate(areas):
    m = area_id == i; mv = m & valid
    n = int(mv.sum())
    props = dict(id=i, name=name, lon=round(lon, 5), lat=round(lat, 5), area_km2=round(poly.area * 111.32 ** 2 * np.cos(np.radians(lat)), 2),
                 mapped_cells=n, pop_total=int(round(pop[m].sum())),
                 pop_high=int(round(pop[mv & (tier >= 3)].sum())),
                 share={NAMES[k]: round(float((tier[mv] == k).mean()), 3) if n else 0 for k in NAMES},
                 mean_prob=round(float(prob[mv].mean()), 3) if n else None,
                 agree_pct=round(100 * float(agree[mv & (oof['lr'] > 0)].mean()), 1) if (mv & (oof['lr'] > 0)).any() else None,
                 schools_high=int(((fac['schools'].area == i) & (fac['schools'].tier >= 3)).sum()),
                 schools=int((fac['schools'].area == i).sum()),
                 health_high=int(((fac['health'].area == i) & (fac['health'].tier >= 3)).sum()),
                 health=int((fac['health'].area == i).sum()))
    feats.append(dict(type='Feature', properties=props, geometry=mapping(poly.simplify(0.0003))))
json.dump(dict(type='FeatureCollection', features=feats), open(f'{OUT}/areas.geojson', 'w'))
json.dump(dict(type='FeatureCollection', features=[dict(type='Feature', properties={},
          geometry=mapping(lga.simplify(0.0002)))]), open(f'{OUT}/lga.geojson', 'w'))
fp = []
for cat, d in fac.items():
    for _, r in d.iterrows():
        fp.append(dict(type='Feature', geometry=dict(type='Point', coordinates=[round(r.longitude, 5), round(r.latitude, 5)]),
                       properties=dict(kind=cat, name=r['name'], tier=int(r.tier))))
json.dump(dict(type='FeatureCollection', features=fp), open(f'{OUT}/facilities.geojson', 'w'))

# ── per-cell grid for click queries ────────────────────────────────────────
json.dump(dict(west=west, north=north, dx=T.a, dy=T.e, w=W, h=H,
               tier=np.where(valid, tier, 0).ravel().tolist(),
               why=np.where(valid.ravel()[:, None], why, 0).ravel().tolist(),
               prob=np.where(valid, np.round(prob * 100), -1).astype(int).ravel().tolist(),
               lr=oof['lr'].ravel().tolist(), rf=oof['rf'].ravel().tolist(),
               pop=np.round(pop).astype(int).ravel().tolist(), area=area_id.ravel().tolist()),
          open(f'{OUT}/grid.json', 'w'), separators=(',', ':'))

# ── past floods: Sentinel-1 flood pixels and IMERG daily rain ──────────────
ev_tab = pd.read_csv(f'{ROOT}/revision/tables/task1_events.csv')
rain = pd.read_csv(f'{ROOT}/revision/tables/task10b_event_daily_rain.csv')
d30 = 30 / 111320; fx, fy = int((east - west) / d30) + 1, int((north - south) / d30) + 1
events = []
for k in EVENTS:
    t_otsu = float(ev_tab['Otsu threshold (dB)'][k - 1])
    diff = event_images(k)[4]
    fm = flood_map(diff, t_otsu, 2.0).unmask(0).toByte()
    arr = np.load(io.BytesIO(ee.data.computePixels(dict(expression=fm, fileFormat='NPY',
            grid=dict(dimensions=dict(width=fx, height=fy), crsCode='EPSG:4326',
                      affineTransform=dict(scaleX=d30, shearX=0, translateX=west, shearY=0, scaleY=-d30, translateY=north))))))
    arr = arr[arr.dtype.names[0]] if arr.dtype.names else arr
    im = np.zeros((fy, fx, 4), np.uint8); im[arr == 1] = (24, 95, 210, 235)
    png(im, f'event_{k}.png')
    ys, xs = np.nonzero(arr == 1)
    lon_e, lat_e = west + (xs + .5) * d30, north - (ys + .5) * d30
    rr, cc = rasterio.transform.rowcol(T, lon_e, lat_e); rr, cc = np.array(rr), np.array(cc)
    ok = (rr >= 0) & (rr < H) & (cc >= 0) & (cc < W)
    t_at = tier[rr[ok], cc[ok]]; t_at = t_at[t_at >= 1]
    label = EVENTS[k][4]
    r = rain[rain.Event.str.startswith(f'Event {k}')]
    events.append(dict(id=k, label=label.split(': ')[1], dates=EVENTS[k][5], source=EVENTS[k][6],
                       pre=f'{EVENTS[k][0]} to {EVENTS[k][1]}', post=f'{EVENTS[k][2]} to {EVENTS[k][3]}',
                       flood_pixels_30m=int((arr == 1).sum()),
                       share_in_high=round(float((t_at >= 3).mean()), 3) if len(t_at) else None,
                       rain=[dict(date=d, mm=round(float(v), 1)) for d, v in zip(r.date, r.lga_mean_mm)]))
json.dump(dict(bounds=[[west, north], [west + fx * d30, north], [west + fx * d30, north - fy * d30], [west, north - fy * d30]],
               events=events), open(f'{OUT}/events.json', 'w'), indent=1)

# ── downloads and metadata ─────────────────────────────────────────────────
shutil.rmtree(f'{OUT}/downloads'); os.makedirs(f'{OUT}/downloads')
shutil.copy(f'{ROOT}/revision/data/oof_susceptibility_lr.tif', f'{OUT}/downloads/flood_susceptibility_lr_oof.tif')
pd.concat([d.assign(kind=cat, lr_class=d.tier.map(NAMES).fillna('Not scored'))[['kind', 'name', 'longitude', 'latitude', 'lr_class']]
           for cat, d in fac.items()]).to_csv(f'{OUT}/downloads/facilities_by_class.csv', index=False)
s6 = pd.read_csv(f'{ROOT}/revision/tables/task6a_summary.csv')
json.dump(dict(built=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'),
               image_coords=coords, total_pop=int(round(pop.sum())), pop_high=int(round(pop[valid & (tier >= 3)].sum())),
               mapped_km2=round(valid.sum() * abs(T.a * T.e) * 111.32 ** 2 * np.cos(np.radians(6.46)), 2),
               spatial_cv=s6.to_dict(orient='records'),
               features=FEATURES, coef=[round(float(c), 4) for c in coef],
               scaler_mean=sc.mean_.tolist(), scaler_scale=sc.scale_.tolist(),
               pop_by_class={NAMES[k]: int(round(pop[valid & (tier == k)].sum())) for k in NAMES} |
                            {'Not scored': int(round(pop[in_lga & ~valid].sum()))},
               facilities_high={c: f'{int((d.tier >= 3).sum())} of {len(d)}' for c, d in fac.items()},
               agree_share=round(float(same[valid & (oof['lr'] > 0)].mean()), 3)),
          open(f'{OUT}/meta.json', 'w'), indent=1)
print(json.dumps([(f['properties']['name'], f['properties']['pop_high'], f['properties']['mapped_cells']) for f in feats]))
print([ (e['label'], e['flood_pixels_30m'], e['share_in_high']) for e in events])
