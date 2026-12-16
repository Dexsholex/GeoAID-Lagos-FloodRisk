"""Task 4(a, b): input-layer documentation, read from NB02-NB06 code and outputs.
Every entry is taken from the notebook source; nothing is inferred beyond it."""
import pandas as pd
from common import TAB

NB06 = ('NB06 to 100 m (0.0009°): topo stack bilinear; the whole rainfall_lulc_ndvi stack '
        'nearest-neighbour (one method per file, chosen for lulc); soil_distance bilinear; GPM bilinear')
rows = [
 # feature, source, dates, native res, units, processing, EE export, resampling to 100 m
 ('elevation', 'USGS/SRTMGL1_003', 'Feb 2000 (SRTM mission)', '1 arc-sec (~30 m)', 'm (EGM96)',
  'clip to LGA', '30 m, EPSG:4326', 'bilinear (NB06)'),
 ('slope', 'USGS/SRTMGL1_003', '2000', '~30 m', 'degrees', 'ee.Terrain.slope', '30 m', 'bilinear'),
 ('aspect', 'USGS/SRTMGL1_003', '2000', '~30 m', 'degrees from north', 'ee.Terrain.aspect', '30 m', 'bilinear'),
 ('flow_accumulation', 'WWF/HydroSHEDS/15ACC', 'HydroSHEDS v1 (SRTM-based)', '15 arc-sec (~460 m)', 'number of upstream cells',
  'clip only; not derived from the 30 m DEM', 'exported at 30 m (oversampled)', 'bilinear'),
 ('twi', 'HydroSHEDS 15ACC + SRTM slope', '2000', 'mixed (~460 m / 30 m)', 'dimensionless',
  'ln(flow_acc / tan-free slope in radians, floor 0.001); uses cell count, not specific catchment area', '30 m', 'bilinear'),
 ('curvature', 'USGS/SRTMGL1_003', '2000', '~30 m', 'm (sum of 8-neighbour differences)',
  'convolve(ee.Kernel.laplacian8(normalize=False)); not a standard curvature in 1/m', '30 m', 'bilinear'),
 ('mean_annual_rainfall', 'UCSB-CHG/CHIRPS/DAILY', '2013-01-01 to 2023-12-30 (end date exclusive)', '0.05° (~5.5 km)', 'mm / year',
  'sum of daily rain / 10. The period spans 11 years less one day, so values are ~10% high (constant factor)', '100 m', 'nearest (stack rule)'),
 ('mean_rainy_days', 'UCSB-CHG/CHIRPS/DAILY', 'as above', '~5.5 km', 'days / year', 'count of days > 1 mm / 10 (same 11-year issue)', '100 m', 'nearest'),
 ('extreme_rain_freq', 'UCSB-CHG/CHIRPS/DAILY', 'as above', '~5.5 km', 'days / year', 'count of days > 50 mm / 10 (same issue)', '100 m', 'nearest'),
 ('lulc', 'ESA/WorldCover/v200', '2021', '10 m', 'class code', 'first image, clip', '100 m (EE default nearest)', 'nearest (categorical: confirmed)'),
 ('ndvi', 'COPERNICUS/S2_SR_HARMONIZED', 'Nov-Mar months, 2020-01-01 to 2023-12-31', '10 m', 'dimensionless',
  'scenes < 20% cloudy; SCL classes 3, 8, 9, 10 masked; (B8-B4)/(B8+B4); median', '100 m', 'nearest'),
 ('soil_permeability', 'OpenLandMap/SOL/SOL_SAND-WFRACTION_USDA-3A1A1A_M/v02, band b0 (fallback: SoilGrids asset not found)',
  'static', '250 m', 'sand % / 2 (not a permeability)', 'surface (0 cm) sand content divided by 2', '100 m', 'bilinear'),
 ('distance_to_drainage', 'JRC/GSW1_4/GlobalSurfaceWater occurrence', '1984-2021', '30 m', 'm',
  'fastDistanceTransform of occurrence > 10, sqrt x 30 m: distance to the nearest pixel that was water > 10% of the time. '
  'This is distance to surface water, not to a drainage network', '100 m', 'bilinear'),
 ('gpm_antecedent_rainfall', 'NASA/GPM_L3/IMERG_V07 (half-hourly)', '72 h before each event: 2017-07-04/07, 2020-06-14/17, 2021-07-13/16, 2022-07-06/09',
  '0.1° (~11 km)', 'mm (mean of four 72 h totals)', 'sum(precipitation mm/hr) x 0.5 h per event; mean of the four events', '500 m', 'bilinear'),
 ('distance_to_river (dropped)', 'WWF/HydroSHEDS/15ACC', 'HydroSHEDS v1', '~460 m', 'm',
  'fastDistanceTransform of flow_acc > 200 cells, sqrt x 500 m; max 28.6 km in an LGA ~15 km across', '100 m', 'bilinear'),
 ('HAND (dropped)', 'USGS/SRTMGL1_003 + JRC occurrence > 5', '2000 / 1984-2021', '100 m', 'm',
  'elevation minus focal-minimum channel elevation (5 km radius); removed in NB04 (see methods log)', 'not used', '-'),
]
cols = ['Feature', 'Source (Earth Engine asset)', 'Date range', 'Native resolution', 'Units',
        'Processing', 'Export from Earth Engine', 'Resampling to 100 m']
t = pd.DataFrame(rows, columns=cols)
t['Final CRS'] = 'EPSG:4326, 0.0009° (~100 m)'
t['NB06 note'] = NB06
t.to_csv(f'{TAB}/task4a_layers.csv', index=False)
print(t[['Feature', 'Native resolution', 'Resampling to 100 m']].to_string())
