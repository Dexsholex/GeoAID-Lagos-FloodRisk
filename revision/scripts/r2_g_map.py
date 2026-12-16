"""Round 2, item G: LR out-of-fold map with schools, health facilities and
major roads (OpenStreetMap, 16 Dec 2026 query), LGA boundary, scale bar,
north arrow, coordinates and CRS. Unscored cells light grey; cells that
ESA WorldCover 2021 labels herbaceous wetland (90) or mangroves (95), which
were never eligible for sampling, are hatched (majority class per 100 m cell)."""
import io, json
import numpy as np
import pandas as pd
import rasterio
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
from shapely.geometry import shape, LineString
from common import *
from ee_common import ee

with rasterio.open(f'{RDATA}/oof_susceptibility_lr.tif') as s:
    c = s.read(2); tier = np.where(c < 0, 0, c).astype(int); T = s.transform; H, W = c.shape
lga = shape(json.load(open(f'{DATA}/amuwo_odofin_boundary.geojson'))['features'][0]['geometry'])
from rasterio.features import geometry_mask
in_lga = ~geometry_mask([lga], out_shape=(H, W), transform=T)

wc = ee.ImageCollection("ESA/WorldCover/v200").first().reduceResolution(ee.Reducer.mode(), maxPixels=200) \
       .reproject(crs='EPSG:4326', crsTransform=[T.a, 0, T.c, 0, T.e, T.f])
a = np.load(io.BytesIO(ee.data.computePixels(dict(expression=wc.toByte(), fileFormat='NPY',
        grid=dict(dimensions=dict(width=W, height=H), crsCode='EPSG:4326',
                  affineTransform=dict(scaleX=T.a, shearX=0, translateX=T.c, shearY=0, scaleY=T.e, translateY=T.f))))))
wc = a[a.dtype.names[0]] if a.dtype.names else a
wet = np.isin(wc, [90, 95]) & in_lga
print('wetland/mangrove cells in LGA:', int(wet.sum()), '| of which scored:', int((wet & (tier > 0)).sum()))

js = json.load(open(f'{RDATA}/osm_query_2026-12-16.json'))
fac = pd.read_csv(f'{TAB}/r2_e_facilities_osm_2026-12-16.csv')
ext = [T.c, T.c + W * T.a, T.f + H * T.e, T.f]
fig, ax = plt.subplots(figsize=(9, 6.6))
ax.imshow(np.where(in_lga & (tier == 0), 1, np.nan), cmap=ListedColormap(['#d9d9d9']), extent=ext, interpolation='nearest')
cm = ListedColormap(['#fef0d9', '#fdcc8a', '#fc8d59', '#d7301f'])
ax.imshow(np.where(tier > 0, tier, np.nan), cmap=cm, vmin=0.5, vmax=4.5, extent=ext, interpolation='nearest')
ax.contourf(np.linspace(ext[0], ext[1], W), np.linspace(ext[3], ext[2], H), wet.astype(float), levels=[0.5, 1.5],
            colors='none', hatches=['////'])
for e in js['elements']:
    if e['type'] == 'way' and 'highway' in e.get('tags', {}):
        g = LineString([(p['lon'], p['lat']) for p in e['geometry']]).intersection(lga)
        for part in (g.geoms if hasattr(g, 'geoms') else [g]):
            if part.geom_type == 'LineString':
                x, y = part.xy; ax.plot(x, y, color='#333333', lw=0.9, alpha=0.85)
for kind, col, mk in [('Schools', '#6d4ce0', 'o'), ('Health facilities', '#0f8a7e', 's')]:
    d = fac[fac.kind == kind]
    ax.scatter(d.lon, d.lat, s=14, c=col, marker=mk, edgecolors='white', linewidths=0.5, zorder=5)
x, y = lga.exterior.xy; ax.plot(x, y, color='black', lw=1)
ax.set_aspect(1 / np.cos(np.radians(6.46)))
ax.set_xlabel('Longitude (°E)'); ax.set_ylabel('Latitude (°N)'); ax.grid(color='#999999', lw=0.3, ls=':')
kmd = 111.32 * np.cos(np.radians(6.46)); x0, y0 = ext[0] + 0.01, ext[2] + 0.008
ax.plot([x0, x0 + 2 / kmd], [y0, y0], color='black', lw=3); ax.text(x0 + 1 / kmd, y0 + 0.003, '2 km', ha='center', fontsize=8)
ax.annotate('N', xy=(0.95, 0.96), xytext=(0.95, 0.86), xycoords='axes fraction', arrowprops=dict(arrowstyle='-|>', color='black'),
            ha='center', fontweight='bold')
handles = [Patch(color=cm.colors[i], label=n) for i, n in enumerate(['Low', 'Moderate', 'High', 'Very High'])] + [
    Patch(color='#d9d9d9', label='Not scored'),
    Patch(facecolor='none', edgecolor='black', hatch='////', label='WorldCover wetland or mangrove'),
    Line2D([], [], color='#333333', lw=1, label='Major road (OSM)'),
    Line2D([], [], marker='o', ls='', color='#6d4ce0', markeredgecolor='white', label=f"School (n = {(fac.kind == 'Schools').sum()})"),
    Line2D([], [], marker='s', ls='', color='#0f8a7e', markeredgecolor='white', label=f"Health facility (n = {(fac.kind == 'Health facilities').sum()})")]
ax.legend(handles=handles, loc='upper left', bbox_to_anchor=(1.01, 1), borderaxespad=0, fontsize=7.5,
          title='Relative susceptibility (quartiles)', title_fontsize=7.5)
ax.set_title('Logistic Regression out-of-fold susceptibility with exposed assets, Amuwo Odofin\n'
             'WGS 84 (EPSG:4326), 100 m; OpenStreetMap queried 16 Dec 2026', fontsize=9, loc='left')
plt.savefig(f'{FIG}/oof_susceptibility_lr_assets.png', dpi=300, bbox_inches='tight'); plt.close()
