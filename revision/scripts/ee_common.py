"""NB05 pipeline as importable functions (identical settings), for Tasks 1 and 2."""
import numpy as np
import ee

ee.Initialize(project='ee-festac')
SCALE = 30
geom = ee.FeatureCollection("FAO/GAUL/2015/level2") \
         .filter(ee.Filter.eq('ADM0_NAME', 'Nigeria')).filter(ee.Filter.eq('ADM1_NAME', 'Lagos')) \
         .filter(ee.Filter.stringContains('ADM2_NAME', 'Amuwo Odofin')).geometry()

jrc = ee.Image("JRC/GSW1_4/GlobalSurfaceWater").select('occurrence')
not_water = jrc.unmask(0).lt(5)
wc = ee.ImageCollection("ESA/WorldCover/v200").first()
WC_KEPT = {10: 'Tree cover', 30: 'Grassland', 40: 'Cropland', 50: 'Built-up', 60: 'Bare / sparse vegetation'}
land = wc.remap(list(WC_KEPT), [1] * len(WC_KEPT), 0).eq(1)
eligible = not_water.And(land)

EVENTS = {   # key: (pre_start, pre_end, post_start, post_end, label, flood dates, source as logged)
    1: ('2017-06-15', '2017-06-30', '2017-07-08', '2017-07-22', 'Event 1: 07-08 July 2017', '07-08 Jul 2017',
        'NiMet post-event report (Vanguard, 14 Jul 2017)'),
    2: ('2020-05-28', '2020-06-10', '2020-06-19', '2020-07-01', 'Event 2: 17-19 June 2020', '17-19 Jun 2020',
        'FloodList, 19 Jun 2020, quoting LASEMA'),
    3: ('2021-06-28', '2021-07-08', '2021-07-16', '2021-07-25', 'Event 3: 16 July 2021', '16 Jul 2021',
        'FloodList, Jul 2021'),
    4: ('2022-06-19', '2022-07-01', '2022-07-10', '2022-07-20', 'Event 4: 09-10 July 2022', '09-10 Jul 2022',
        'Punch, 13 Jul 2022; NEMA statement'),
}


def s1(start, end):
    return ee.ImageCollection("COPERNICUS/S1_GRD").filterBounds(geom).filterDate(start, end) \
             .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VV')) \
             .filter(ee.Filter.eq('instrumentMode', 'IW')).select('VV')


def speckle(img):
    lin = ee.Image(10).pow(img.divide(10))
    return lin.reduceNeighborhood(ee.Reducer.mean(), ee.Kernel.square(1)).log10().multiply(10).rename(img.bandNames())


def otsu(image):
    band = image.bandNames().get(0).getInfo()
    h = image.reduceRegion(ee.Reducer.histogram(maxBuckets=256), geom, SCALE, maxPixels=1e9, bestEffort=True).getInfo()[band]
    counts, means = np.array(h['histogram']), np.array(h['bucketMeans'])
    total, best_t, best_v = counts.sum(), means[0], 0.0
    for i in range(1, len(counts)):
        w0, w1 = counts[:i].sum() / total, counts[i:].sum() / total
        if w0 == 0 or w1 == 0:
            continue
        mu0 = (counts[:i] * means[:i]).sum() / counts[:i].sum()
        mu1 = (counts[i:] * means[i:]).sum() / counts[i:].sum()
        v = w0 * w1 * (mu0 - mu1) ** 2
        if v > best_v:
            best_v, best_t = v, means[i]
    return float(best_t)


def event_images(k):
    ps, pe, qs, qe = EVENTS[k][:4]
    pre_c, post_c = s1(ps, pe), s1(qs, qe)
    pre = speckle(pre_c.median().clip(geom).rename('VV')).updateMask(eligible)
    post = speckle(post_c.median().clip(geom).rename('VV')).updateMask(eligible)
    diff = pre.subtract(post).rename('difference')
    return pre_c, post_c, pre, post, diff


def flood_map(diff, otsu_t, floor_db):
    return diff.gt(otsu_t).And(diff.gt(floor_db)).clip(geom).rename('flood')


def count(img, reducer=None):
    r = (reducer or ee.Reducer.sum())
    return img.reduceRegion(r, geom, SCALE, maxPixels=1e9).getInfo()


def composite(maps):
    return ee.ImageCollection(maps).max().clip(geom).rename('flood_label')


def sample_points(comp):
    args = dict(numPoints=5000, classBand='flood_label', region=geom, scale=SCALE, seed=42, geometries=True)
    f = comp.eq(1).selfMask().rename('flood_label').stratifiedSample(**args)
    n = ee.Image(0).rename('flood_label').updateMask(comp.eq(0)).stratifiedSample(**args)
    feats = f.getInfo()['features'] + n.getInfo()['features']   # 5,000 each: under the getInfo limit
    return [(ft['geometry']['coordinates'][0], ft['geometry']['coordinates'][1], ft['properties']['flood_label'])
            for ft in feats]
