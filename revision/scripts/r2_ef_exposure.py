"""Round 2, items E and F: exposure on one OpenStreetMap base.

One Overpass query, run on 16 Dec 2026, with NB09's tags; the raw response is
saved (revision/data/osm_query_2026-12-16.json) so every count can be redone.
Schools: amenity=school; health: amenity~hospital|clinic|doctors (nodes, and
ways by their centre); major roads: highway~primary|secondary|tertiary|trunk.
Everything is clipped to the LGA polygon. For the LR and RF out-of-fold maps:
facilities per class, ways per class (class under each way's midpoint, the
NB09 rule) and road length per class (each way cut into ~10 m steps, each step
given the class under its midpoint). NoData = no class (water, wetland,
mangrove, missing data). Population per class is WorldPop 2020 summed onto the
grid (pipeline/build_static.py, site/data/meta.json); it is computed for the
LR map only.
"""
import datetime, json, os, time
import numpy as np
import pandas as pd
import rasterio
import requests
from pyproj import Geod
from shapely.geometry import shape, Point, LineString
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from common import *

NAMES = {0: 'NoData', 1: 'Low', 2: 'Moderate', 3: 'High', 4: 'Very High'}
maps = {}
for tag, name in [('lr', 'OOF Logistic Regression'), ('rf', 'OOF Random Forest')]:
    with rasterio.open(f'{RDATA}/oof_susceptibility_{tag}.tif') as s:
        c = s.read(2); maps[name] = np.where(c < 0, 0, c).astype(int); T = s.transform; H, W = c.shape
lga = shape(json.load(open(f'{DATA}/amuwo_odofin_boundary.geojson'))['features'][0]['geometry'])

RAW = f'{RDATA}/osm_query_2026-12-16.json'
if not os.path.exists(RAW):
    b = lga.bounds; bbox = f'{b[1]},{b[0]},{b[3]},{b[2]}'
    q = (f'[out:json][timeout:120];('
         f'way["highway"~"primary|secondary|tertiary|trunk"]({bbox});'
         f'node["amenity"="school"]({bbox});way["amenity"="school"]({bbox});'
         f'node["amenity"~"hospital|clinic|doctors"]({bbox});way["amenity"~"hospital|clinic|doctors"]({bbox});'
         f');out geom;')
    for attempt in range(6):
        r = requests.post('https://overpass-api.de/api/interpreter', data={'data': q},
                          headers={'User-Agent': 'research-reproduction-script/1.0'}, timeout=240)
        if r.ok and r.text.lstrip().startswith('{'):
            break
        time.sleep(20)
    js = r.json()
    js['query_utc'] = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M')
    js['query'] = q
    json.dump(js, open(RAW, 'w'))
js = json.load(open(RAW))
els = js['elements']

def cls_at(t, lon, lat):
    r, c = rasterio.transform.rowcol(T, np.atleast_1d(lon), np.atleast_1d(lat))
    r, c = np.array(r), np.array(c)
    ok = (r >= 0) & (r < H) & (c >= 0) & (c < W)
    out = np.zeros(len(r), int); out[ok] = t[r[ok], c[ok]]
    return out

fac = []
for e in els:
    tg = e.get('tags', {}); am = tg.get('amenity', '')
    kind = 'Schools' if am == 'school' else 'Health facilities' if am in ('hospital', 'clinic', 'doctors') else None
    if not kind: continue
    if e['type'] == 'node': lon, lat = e['lon'], e['lat']
    else:
        g = e.get('geometry', [])
        if not g: continue
        lon, lat = np.mean([p['lon'] for p in g]), np.mean([p['lat'] for p in g])
    if lga.contains(Point(lon, lat)):
        fac.append(dict(kind=kind, osm=f"{e['type']}/{e['id']}", name=tg.get('name', ''), lon=lon, lat=lat))
fac = pd.DataFrame(fac)

geod = Geod(ellps='WGS84')
roads = []          # one row per way inside the LGA
steps = []          # ~10 m steps: (way index, lon, lat, length km)
for e in els:
    if 'highway' not in e.get('tags', {}) or e['type'] != 'way': continue
    pts = [(p['lon'], p['lat']) for p in e.get('geometry', [])]
    if len(pts) < 2: continue
    line = LineString(pts).intersection(lga)
    if line.is_empty: continue
    parts = [g for g in (line.geoms if hasattr(line, 'geoms') else [line]) if g.geom_type == 'LineString']
    if not parts: continue
    i = len(roads)
    longest = max(parts, key=lambda g: g.length); mid = longest.interpolate(0.5, normalized=True)
    roads.append(dict(osm=f"way/{e['id']}", name=e['tags'].get('name', ''), highway=e['tags']['highway'], mid_lon=mid.x, mid_lat=mid.y))
    for part in parts:
        xy = np.array(part.coords)
        for (xa, ya), (xb, yb) in zip(xy[:-1], xy[1:]):
            seg = abs(geod.line_length([xa, xb], [ya, yb])); n = max(1, int(seg // 10))
            f = (np.arange(n) + 0.5) / n
            for fx, fy in zip(xa + (xb - xa) * f, ya + (yb - ya) * f):
                steps.append((i, fx, fy, seg / n / 1000))
roads = pd.DataFrame(roads); steps = pd.DataFrame(steps, columns=['way', 'lon', 'lat', 'km'])

rows = []
for name, t in maps.items():
    for kind in ['Schools', 'Health facilities']:
        d = fac[fac.kind == kind]; c = cls_at(t, d.lon.values, d.lat.values)
        rows.append(dict(Map=name, Item=kind, unit='count', total=len(d), **{NAMES[k]: int((c == k).sum()) for k in NAMES}))
    c = cls_at(t, roads.mid_lon.values, roads.mid_lat.values)
    rows.append(dict(Map=name, Item='Major roads (ways, class at midpoint)', unit='count', total=len(roads), **{NAMES[k]: int((c == k).sum()) for k in NAMES}))
    c = cls_at(t, steps.lon.values, steps.lat.values)
    rows.append(dict(Map=name, Item='Major roads (length)', unit='km', total=round(steps.km.sum(), 2),
                     **{NAMES[k]: round(float(steps.km[c == k].sum()), 2) for k in NAMES}))
tab = pd.DataFrame(rows)
tab['High+Very High'] = tab['High'] + tab['Very High']
tab.to_csv(f'{TAB}/r2_e_exposure_osm_2026-12-16.csv', index=False)
fac.to_csv(f'{TAB}/r2_e_facilities_osm_2026-12-16.csv', index=False)
roads.to_csv(f'{TAB}/r2_e_roads_osm_2026-12-16.csv', index=False)

meta = json.load(open(os.path.join(ROOT, 'site', 'data', 'meta.json')))
pop = meta['pop_by_class']
popt = pd.DataFrame([dict(Class=k, population=v) for k, v in pop.items()])
popt.to_csv(f'{TAB}/r2_f_population_lr.csv', index=False)
print('query', js['query_utc'], '| schools', (fac.kind == 'Schools').sum(), '| health', (fac.kind == 'Health facilities').sum(),
      '| ways', len(roads), '| km', round(steps.km.sum(), 2))
print(tab.to_string()); print(popt.to_string())

# ── Figure F: exposure on the LR out-of-fold map ─────────────────────────────
lr = tab[tab.Map == 'OOF Logistic Regression'].set_index('Item')
order = ['Low', 'Moderate', 'High', 'Very High', 'NoData']
col = {'Low': '#fef0d9', 'Moderate': '#fdcc8a', 'High': '#fc8d59', 'Very High': '#d7301f', 'NoData': '#c7ccd3'}
lab = {'NoData': 'Not scored'}
fig, axes = plt.subplots(1, 4, figsize=(13, 3.6), gridspec_kw=dict(width_ratios=[1.25, 1, 1, 1]))
panels = [('(a) Population (WorldPop 2020)', [pop[('Not scored' if k == 'NoData' else k)] for k in order], '{:,.0f}'),
          ('(b) Schools', [lr.loc['Schools', k] for k in order], '{:.0f}'),
          ('(c) Health facilities', [lr.loc['Health facilities', k] for k in order], '{:.0f}'),
          ('(d) Major road length (km)', [lr.loc['Major roads (length)', k] for k in order], '{:.1f}')]
for ax, (title, vals, f) in zip(axes, panels):
    x = np.arange(len(order))
    bars = ax.bar(x, vals, color=[col[k] for k in order], edgecolor='#555555', linewidth=0.5, width=0.75)
    for xi, v in zip(x, vals):
        ax.text(xi, v, f.format(v), ha='center', va='bottom', fontsize=7.5)
    ax.set_xticks(x, [lab.get(k, k) for k in order], rotation=30, ha='right', fontsize=8)
    ax.set_title(title, fontsize=9, loc='left')
    ax.spines[['top', 'right']].set_visible(False); ax.tick_params(axis='y', labelsize=7.5)
    ax.set_ylim(0, max(vals) * 1.15)
axes[0].yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, p: f'{v/1000:.0f}k'))
fig.suptitle('Exposure by class on the Logistic Regression out-of-fold map, Amuwo Odofin '
             '(facilities and roads: OpenStreetMap, queried 16 Dec 2026)', fontsize=9.5, x=0.01, ha='left')
plt.tight_layout(); plt.savefig(f'{FIG}/exposure_lr.png', dpi=300, bbox_inches='tight'); plt.close()
