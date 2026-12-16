"""Task 14: export the final flood label raster (union of the four 2 dB event
maps, 30 m, EPSG:4326) as GeoTIFF for the archive. 1 = flood, 0 = eligible
non-flood land, NoData (255) = masked (permanent water, non-eligible land cover,
outside the LGA)."""
import io
import numpy as np, pandas as pd, rasterio
from ee_common import ee, geom, eligible, event_images, flood_map, composite, EVENTS, count
from common import TAB, RDATA

t = pd.read_csv(f'{TAB}/task1_events.csv')['Otsu threshold (dB)'].tolist()
comp = composite([flood_map(event_images(k)[4], t[k - 1], 2.0) for k in EVENTS])
img = comp.updateMask(eligible).unmask(255).clip(geom).unmask(255).toByte()
bb = geom.bounds().getInfo()['coordinates'][0]
x0, y1 = min(p[0] for p in bb), max(p[1] for p in bb)
d = 30 / 111320
W, H = int((max(p[0] for p in bb) - x0) / d) + 1, int((y1 - min(p[1] for p in bb)) / d) + 1
a = np.load(io.BytesIO(ee.data.computePixels(dict(expression=img, fileFormat='NPY',
      grid=dict(dimensions=dict(width=W, height=H), crsCode='EPSG:4326',
                affineTransform=dict(scaleX=d, shearX=0, translateX=x0, shearY=0, scaleY=-d, translateY=y1))))))
a = a[a.dtype.names[0]] if a.dtype.names else a
with rasterio.open(f'{RDATA}/flood_labels_30m.tif', 'w', driver='GTiff', height=H, width=W, count=1, dtype='uint8',
                   crs='EPSG:4326', transform=rasterio.Affine(d, 0, x0, 0, -d, y1), nodata=255, compress='deflate') as o:
    o.write(a.astype('uint8'), 1)
    o.update_tags(description='GeoAID flood labels: union of four Sentinel-1 VV change maps (2017, 2020, 2021, 2022), '
                              'flood if pre-post > Otsu and > 2.0 dB; 1 flood, 0 non-flood eligible land, 255 masked')
ee_n = count(comp.updateMask(eligible))['flood_label']
print('pixels flood (download grid):', int((a == 1).sum()), '| Earth Engine count:', round(ee_n), '| non-flood:', int((a == 0).sum()))
