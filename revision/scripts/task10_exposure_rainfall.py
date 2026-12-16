"""Task 10 (b, c) population and facilities, Task 10b rainfall activation test.

Population: WorldPop/GP/100m/pop, NGA, 2020 (as NB09), summed onto the 100 m
grid inside the LGA polygon. Facilities: the published point files in
outputs/ (NB09 extraction) are re-assigned to each map. Road lengths need line
geometry, which NB09 did not keep, so roads are re-queried from OpenStreetMap
with NB09's tags; the query date is recorded and counts may differ from 2026."""
import io, json, datetime
import numpy as np
import pandas as pd
import rasterio
import requests
from rasterio.warp import reproject, Resampling
from rasterio.features import geometry_mask
from shapely.geometry import shape, LineString
from pyproj import Geod
from ee_common import ee, geom
from common import DATA, ROOT, RDATA, TAB

gj = json.load(open(f'{DATA}/amuwo_odofin_boundary.geojson'))
lga = shape(gj['features'][0]['geometry']) if len(gj['features']) == 1 else \
      shape({'type': 'GeometryCollection', 'geometries': [f['geometry'] for f in gj['features']]})
with rasterio.open(f'{ROOT}/outputs/flood_risk_tiers.tif') as s:
    pub = s.read(1).astype(int); T = s.transform; H, W = pub.shape
maps = {'Published map': pub}
for tag, name in [('rf', 'OOF Random Forest'), ('lr', 'OOF Logistic Regression')]:
    with rasterio.open(f'{RDATA}/oof_susceptibility_{tag}.tif') as s:
        t = s.read(2); maps[name] = np.where(t < 0, 0, t).astype(int)
in_lga = ~geometry_mask([lga], out_shape=(H, W), transform=T)
NAMES = {0: 'NoData', 1: 'Low', 2: 'Moderate', 3: 'High', 4: 'Very High'}

# ── population ─────────────────────────────────────────────────────────────
wp = ee.ImageCollection("WorldPop/GP/100m/pop").filter(ee.Filter.eq('country', 'NGA')) \
       .filter(ee.Filter.eq('year', 2020)).first()
info = wp.getInfo(); proj = wp.select(0).projection().getInfo()
sx = proj['transform'][0]; sy = proj['transform'][4]
x0, y1 = T.c - 0.01, T.f + 0.01
nx, ny = int((W * T.a + 0.02) / sx), int((H * -T.e + 0.02) / -sy)
x0 = proj['transform'][2] + round((x0 - proj['transform'][2]) / sx) * sx
y1 = proj['transform'][5] + round((y1 - proj['transform'][5]) / sy) * sy
req = dict(expression=wp.select(0).unmask(0).toFloat(), fileFormat='NPY',
           grid=dict(dimensions=dict(width=nx, height=ny), crsCode='EPSG:4326',
                     affineTransform=dict(scaleX=sx, shearX=0, translateX=x0, shearY=0, scaleY=sy, translateY=y1)))
a = np.load(io.BytesIO(ee.data.computePixels(req))); a = a[a.dtype.names[0]] if a.dtype.names else a
src_T = rasterio.Affine(sx, 0, x0, 0, sy, y1)
pop = np.zeros((H, W), 'float64')
reproject(a.astype('float64'), pop, src_transform=src_T, src_crs='EPSG:4326', dst_transform=T, dst_crs='EPSG:4326',
          resampling=Resampling.sum)
pop = np.where(in_lga, pop, 0)
# direct total from Earth Engine inside the polygon, as a check
ee_total = wp.select(0).reduceRegion(ee.Reducer.sum(), ee.Geometry(gj['features'][0]['geometry']), None,
                                     maxPixels=1e9).getInfo()
prow = []
for name, t in maps.items():
    tot = pop.sum(); mapped = pop[(t >= 1)].sum()
    r = dict(Map=name, product='WorldPop/GP/100m/pop NGA 2020 (unconstrained, top-down), 3 arc-sec',
             total_in_lga=tot, ee_direct_total=list(ee_total.values())[0], in_mapped_pixels=mapped, in_nodata_pixels=tot - mapped)
    for k in range(1, 5): r[NAMES[k]] = pop[t == k].sum()
    hv = r['High'] + r['Very High']
    r['High+VeryHigh'] = hv; r['pct_of_lga_total'] = 100 * hv / tot; r['pct_of_mapped'] = 100 * hv / mapped
    prow.append(r)
pp = pd.DataFrame(prow); pp.to_csv(f'{TAB}/task10b_population.csv', index=False)
print(pp.round(1).T.to_string())

# ── facilities from the published NB09 points ──────────────────────────────
frows = []
for cat, f in [('Schools', 'schools'), ('Health facilities', 'health'), ('Major roads (centre points)', 'roads')]:
    d = pd.read_csv(f'{ROOT}/outputs/{f}_risk_exposure.csv')
    r, c = rasterio.transform.rowcol(T, d.longitude.values, d.latitude.values)
    r, c = np.clip(r, 0, H - 1), np.clip(c, 0, W - 1)
    for name, t in maps.items():
        cls = t[r, c]
        row = dict(Category=cat, Map=name, n=len(d))
        for k in range(5): row[NAMES[k]] = int((cls == k).sum())
        row['High+VeryHigh'] = row['High'] + row['Very High']
        frows.append(row)
fac = pd.DataFrame(frows); fac.to_csv(f'{TAB}/task10c_facilities.csv', index=False)
print(fac.to_string())

# ── road length per class (fresh Overpass query with NB09's tags) ──────────
bbox = f"{T.f + H * T.e},{T.c},{T.f},{T.c + W * T.a}"
q = f'[out:json][timeout:90];(way["highway"~"primary|secondary|tertiary|trunk"]({bbox}););out geom;'
roads_note = {}
try:
    resp = requests.post('https://overpass-api.de/api/interpreter', data=q.encode(),
                         headers={'User-Agent': 'research-reproduction-script/1.0'}, timeout=180)
    els = resp.json()['elements']
    geod = Geod(ellps='WGS84')
    rlen = {n: {k: 0.0 for k in range(5)} for n in maps}
    nseg = 0
    for e in els:
        pts = [(p['lon'], p['lat']) for p in e.get('geometry', [])]
        if len(pts) < 2: continue
        line = LineString(pts).intersection(lga)
        if line.is_empty: continue
        nseg += 1
        parts = list(line.geoms) if hasattr(line, 'geoms') else [line]
        for part in parts:
            if part.geom_type != 'LineString': continue
            xy = np.array(part.coords)
            # densify to ~10 m steps and assign each step to the pixel under its midpoint
            for (xa, ya), (xb, yb) in zip(xy[:-1], xy[1:]):
                seg = abs(geod.line_length([xa, xb], [ya, yb]))
                n = max(1, int(seg // 10))
                fx = xa + (xb - xa) * (np.arange(n) + 0.5) / n; fy = ya + (yb - ya) * (np.arange(n) + 0.5) / n
                rr, cc = rasterio.transform.rowcol(T, fx, fy)
                rr, cc = np.clip(rr, 0, H - 1), np.clip(cc, 0, W - 1)
                for name, t in maps.items():
                    for k in range(5): rlen[name][k] += (t[rr, cc] == k).sum() * seg / n / 1000
    rows = [dict(Map=n, **{f'{NAMES[k]}_km': v[k] for k in range(5)},
                 total_km=sum(v.values()), HighVeryHigh_km=v[3] + v[4]) for n, v in rlen.items()]
    pd.DataFrame(rows).to_csv(f'{TAB}/task10c_road_length.csv', index=False)
    roads_note = dict(query_date_utc=datetime.datetime.utcnow().strftime('%Y-%m-%d %H:%M'), endpoint='overpass-api.de',
                      tags='way[highway~primary|secondary|tertiary|trunk]', ways_returned=len(els), ways_in_lga=nseg)
    print(pd.DataFrame(rows).round(2).to_string())
except Exception as e:
    roads_note = dict(error=f'NOT DONE: {type(e).__name__}: {e}')
nb09 = dict(osm_extraction='NB09 run; outputs committed 29 Jul 2026 (a7c4fe3); exact query date not recorded',
            schools='node/way amenity=school', health='node/way amenity~hospital|clinic|doctors',
            roads='way highway~primary|secondary|tertiary|trunk (centre point per way)',
            bbox='tier raster bounds, then clipped to the LGA polygon by point-in-polygon',
            nodata_reason='point falls on a NoData pixel of the tier map (water, wetland/mangrove gaps, raster edge)')
json.dump(dict(nb09=nb09, road_length_query=roads_note), open(f'{TAB}/task10c_osm_notes.json', 'w'), indent=1)
print(roads_note)
