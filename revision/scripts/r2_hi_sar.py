"""Round 2, items H and I (S1).

H: the four events in one figure (4 rows x 3 panels, (a)-(l)): pre-event VV,
   post-event VV (same grey scale, -22 to 2 dB, in every panel) and the flood
   pixels (Otsu AND 2.0 dB floor, eligible land). Same settings as Task 1.
I: S1, every Sentinel-1 scene used: ID, date, orbit, pass, role, event."""
import io, json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from common import *
from ee_common import ee, geom, EVENTS, s1, speckle, flood_map, event_images

ev_tab = pd.read_csv(f'{TAB}/task1_events.csv')

# ── S1 scene table ─────────────────────────────────────────────────────────
rows = []
for k, ev in EVENTS.items():
    for role, (a, b) in (('pre', ev[0:2]), ('post', ev[2:4])):
        for i in s1(a, b).toList(50).getInfo():
            p = i['properties']
            rows.append({'Event': ev[4], 'Role': role, 'Window': f'{a} to {b}', 'Scene ID': i['id'].split('/')[-1],
                         'Date (UTC)': pd.to_datetime(p['system:time_start'], unit='ms').strftime('%Y-%m-%d %H:%M'),
                         'Platform': p.get('platform_number', ''), 'Pass': p['orbitProperties_pass'],
                         'Relative orbit': p.get('relativeOrbitNumber_start'), 'Absolute orbit': p.get('orbitNumber_start'),
                         'Polarisations': '+'.join(p['transmitterReceiverPolarisation']), 'Band used': 'VV'})
s1t = pd.DataFrame(rows)
s1t.to_csv(f'{TAB}/S1_sentinel1_scenes.csv', index=False)
md = ['| ' + ' | '.join(s1t.columns) + ' |', '|' + '---|' * len(s1t.columns)]
md += ['| ' + ' | '.join(str(v) for v in r) + ' |' for r in s1t.itertuples(index=False)]
open(f'{TAB}/S1_sentinel1_scenes.md', 'w', encoding='utf8', newline='\n').write('\n'.join(md) + '\n')
print(s1t.groupby(['Event', 'Role']).size())

# ── combined figure ───────────────────────────────────────────────────────
bb = geom.bounds().getInfo()['coordinates'][0]
xmin, ymin = min(p[0] for p in bb), min(p[1] for p in bb); xmax, ymax = max(p[0] for p in bb), max(p[1] for p in bb)
deg = 30 / 111320; W, H = int((xmax - xmin) / deg), int((ymax - ymin) / deg)
def pixels(img):
    req = dict(expression=img.unmask(-9999).toFloat(), fileFormat='NPY',
               grid=dict(dimensions=dict(width=W, height=H), crsCode='EPSG:4326',
                         affineTransform=dict(scaleX=deg, shearX=0, translateX=xmin, shearY=0, scaleY=-deg, translateY=ymax)))
    a = np.load(io.BytesIO(ee.data.computePixels(req))); a = a[a.dtype.names[0]] if a.dtype.names else a
    return np.where(a == -9999, np.nan, a)
gj = json.load(open(f'{DATA}/amuwo_odofin_boundary.geojson'))
def outline(ax):
    for f in gj['features']:
        g = f['geometry']
        for p in (g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]):
            r = np.array(p[0]); ax.plot(r[:, 0], r[:, 1], color='black', lw=0.5)
ext = [xmin, xmin + W * deg, ymax - H * deg, ymax]
fig, axs = plt.subplots(4, 3, figsize=(12, 13.2))
letters = iter('abcdefghijkl')
for k in EVENTS:
    _, _, _, _, diff = event_images(k)
    t = float(ev_tab['Otsu threshold (dB)'][k - 1])
    A = pixels(speckle(s1(*EVENTS[k][0:2]).median().clip(geom).rename('VV')))
    B = pixels(speckle(s1(*EVENTS[k][2:4]).median().clip(geom).rename('VV')))
    F = pixels(flood_map(diff, t, 2.0).selfMask())
    n_ee = int(ev_tab['Flood pixels (Otsu AND 2 dB)'][k - 1])
    row = axs[k - 1]
    for ax, arr, ttl in [(row[0], A, f'pre-event VV, {EVENTS[k][0]} to {EVENTS[k][1]}'),
                         (row[1], B, f'post-event VV, {EVENTS[k][2]} to {EVENTS[k][3]}')]:
        im = ax.imshow(arr, cmap='gray', vmin=-22, vmax=2, extent=ext)
        ax.set_title(f'({next(letters)}) {ttl}', fontsize=8, loc='left')
    row[2].imshow(np.where(np.isfinite(A), 0.92, np.nan), cmap='gray', vmin=0, vmax=1, extent=ext)
    row[2].imshow(np.where(F == 1, 1, np.nan), cmap=ListedColormap(['#0b3d91']), vmin=0, vmax=1, extent=ext, interpolation='nearest')
    row[2].set_title(f'({next(letters)}) flood pixels: {n_ee:,}', fontsize=8, loc='left')
    row[0].set_ylabel(f'{EVENTS[k][5]}\nLatitude (°N)', fontsize=8)
    for ax in row:
        outline(ax); ax.set_aspect(1 / np.cos(np.radians(6.46))); ax.tick_params(labelsize=6)
for ax in axs[3]: ax.set_xlabel('Longitude (°E)', fontsize=7)
kmd = 111.32 * np.cos(np.radians(6.46)); x0, y0 = xmin + 0.01, ymin + 0.006
ax = axs[0, 2]
ax.plot([x0, x0 + 2 / kmd], [y0, y0], color='black', lw=3); ax.text(x0 + 1 / kmd, y0 + 0.003, '2 km', ha='center', fontsize=7)
ax.annotate('N', xy=(0.93, 0.95), xytext=(0.93, 0.82), xycoords='axes fraction', arrowprops=dict(arrowstyle='-|>'), ha='center', fontweight='bold')
fig.subplots_adjust(left=0.07, right=0.9, top=0.95, bottom=0.05, hspace=0.18, wspace=0.12)
cax = fig.add_axes([0.915, 0.4, 0.012, 0.25])
fig.colorbar(im, cax=cax, label='σ⁰ VV (dB), 3 × 3 mean, median composite')
fig.text(0.07, 0.965, 'Sentinel-1 GRD IW, VV. Flood pixels: backscatter drop above the Otsu threshold and the 2.0 dB floor, '
         'eligible land only. WGS 84 (EPSG:4326), 30 m.', fontsize=8.5)
plt.savefig(f'{FIG}/sar_events_all.png', dpi=300, bbox_inches='tight'); plt.close()
print('figure written')
