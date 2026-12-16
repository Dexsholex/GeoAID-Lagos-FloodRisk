"""Task 12: SRTM vs Copernicus GLO-30. Elevation, slope, aspect, curvature and
TWI are rebuilt from each DEM with identical code (NB02 formulas, 30 m, then
bilinear to the aligned 100 m grid); flow_accumulation stays HydroSHEDS 15ACC
in both, as in NB02. All other features come from the aligned stack."""
import io, json
import numpy as np
import pandas as pd
import rasterio
from rasterio.warp import reproject, Resampling
from sklearn.metrics import roc_auc_score
from ee_common import ee, geom
from common import *

with rasterio.open(f'{RDATA}/aligned_feature_stack_100m.tif') as s:
    stack = s.read().astype('float64'); T = s.transform; H, W = s.height, s.width
stack[stack == -9999] = np.nan

def terrain(dem):
    dem = dem.rename('elevation')
    slope = ee.Terrain.slope(dem); aspect = ee.Terrain.aspect(dem)
    fa = ee.Image("WWF/HydroSHEDS/15ACC").rename('fa')
    srad = slope.multiply(np.pi / 180); srad = srad.where(srad.lt(0.001), 0.001)
    twi = fa.divide(srad).log()
    curv = dem.convolve(ee.Kernel.laplacian8(normalize=False))
    return ee.Image.cat([dem, slope, aspect, curv, twi]).rename(['elevation', 'slope', 'aspect', 'curvature', 'twi']).clip(geom)

d30 = 30 / 111320
x0, y1 = T.c, T.f; nx, ny = int(W * T.a / d30) + 1, int(H * -T.e / d30) + 1
def pixels(img):
    req = dict(expression=img.unmask(-9999).toFloat(), fileFormat='NPY',
               grid=dict(dimensions=dict(width=nx, height=ny), crsCode='EPSG:4326',
                         affineTransform=dict(scaleX=d30, shearX=0, translateX=x0, shearY=0, scaleY=-d30, translateY=y1)))
    a = np.load(io.BytesIO(ee.data.computePixels(req)))
    return np.stack([np.where(a[n] == -9999, np.nan, a[n]) for n in a.dtype.names])

srtm = ee.Image("USGS/SRTMGL1_003")
glo = ee.ImageCollection("COPERNICUS/DEM/GLO30").select('DEM').mosaic().setDefaultProjection(srtm.projection())
src_T = rasterio.Affine(d30, 0, x0, 0, -d30, y1)
pts = pd.read_csv(f'{DATA}/training_points_amuwo_odofin.csv')
xy = pts['.geo'].apply(lambda g: json.loads(g)['coordinates'])
r, c = rasterio.transform.rowcol(T, xy.str[0].values, xy.str[1].values); r, c = np.array(r), np.array(c)
rows, idx = [], {f: FEATURES.index(f) for f in ['elevation', 'slope', 'aspect', 'curvature', 'twi']}
for name, dem in [('SRTM (rebuilt, same code)', srtm), ('Copernicus GLO-30', glo)]:
    a30 = pixels(terrain(dem))
    neg30 = int(np.nansum(a30[0] < 0))
    st = stack.copy()
    for i, f in enumerate(['elevation', 'slope', 'aspect', 'curvature', 'twi']):
        out = np.full((H, W), np.nan)
        reproject(a30[i], out, src_transform=src_T, src_crs='EPSG:4326', dst_transform=T, dst_crs='EPSG:4326',
                  resampling=Resampling.bilinear, src_nodata=np.nan, dst_nodata=np.nan)
        st[idx[f]] = out
    valid = np.all(np.isfinite(st), axis=0)
    d = pd.DataFrame(st[:, r, c].T, columns=FEATURES).assign(longitude=xy.str[0].values, latitude=xy.str[1].values,
                                                              flood_label=pts['flood_label'].values).dropna()
    yv = d['flood_label'].astype(int).values
    f, _ = block_folds(d['longitude'].values, d['latitude'].values, 5, SEED)
    row = dict(DEM=name, n_samples=len(d), negative_elev_pixels_30m=neg30,
               negative_elev_pixels_100m_valid=int((st[0][valid] < 0).sum()), valid_100m_pixels=int(valid.sum()))
    for m in MAIN_MODELS:
        aucs = [roc_auc_score(yv[f == k], fit_predict(m, d[FEATURES].values[f != k], yv[f != k], d[FEATURES].values[f == k]))
                for k in range(5)]
        row[f'{m} AUC'] = np.mean(aucs); row[f'{m} SD'] = np.std(aucs)
    rows.append(row); print(row, flush=True)
pd.DataFrame(rows).to_csv(f'{TAB}/task12_dem_comparison.csv', index=False)
