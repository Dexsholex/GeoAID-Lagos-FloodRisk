"""Task 10b: rainfall activation layer. Daily IMERG totals over the LGA (mean of
pixels, Africa/Lagos calendar days), compared with the dashboard's 50 mm / 24 h
threshold, for the four events (event day and 7 days before) and the 2023 and
2024 rainy seasons (April-October)."""
import json
import pandas as pd
from ee_common import ee, geom
from common import TAB

IMERG = "NASA/GPM_L3/IMERG_V07"
THRESH = 50.0

def daily(start, n_days):
    s = ee.Date(start, 'Africa/Lagos')
    def one(i):
        d0 = s.advance(i, 'day'); d1 = d0.advance(1, 'day')
        col = ee.ImageCollection(IMERG).filterBounds(geom).filterDate(d0, d1).select('precipitation')
        mm = ee.Algorithms.If(col.size().gt(0),
                              col.sum().multiply(0.5).reduceRegion(ee.Reducer.mean(), geom, 1000).get('precipitation'), None)
        mx = ee.Algorithms.If(col.size().gt(0),
                              col.sum().multiply(0.5).reduceRegion(ee.Reducer.max(), geom, 1000).get('precipitation'), None)
        return ee.Feature(None, {'date': d0.format('YYYY-MM-dd', 'Africa/Lagos'), 'n_images': col.size(),
                                 'lga_mean_mm': mm, 'lga_max_pixel_mm': mx})
    fc = ee.FeatureCollection(ee.List.sequence(0, n_days - 1).map(one))
    return pd.DataFrame([f['properties'] for f in fc.getInfo()['features']])

events = {'Event 1 (07-08 Jul 2017)': ('2017-07-01', 9), 'Event 2 (17-19 Jun 2020)': ('2020-06-10', 10),
          'Event 3 (16 Jul 2021)': ('2021-07-09', 8), 'Event 4 (09-10 Jul 2022)': ('2022-07-02', 9)}
ev = []
for name, (start, n) in events.items():
    d = daily(start, n); d.insert(0, 'Event', name); ev.append(d)
ev = pd.concat(ev); ev['triggers_50mm'] = ev['lga_mean_mm'] >= THRESH
ev.to_csv(f'{TAB}/task10b_event_daily_rain.csv', index=False)
print(ev.round(1).to_string())

seasons = []
for yr in (2023, 2024):
    d = daily(f'{yr}-04-01', 214); d['year'] = yr; seasons.append(d)
se = pd.concat(seasons); se['triggers_50mm'] = se['lga_mean_mm'] >= THRESH
se.to_csv(f'{TAB}/task10b_season_daily_rain.csv', index=False)
summ = se.groupby('year').agg(days=('date', 'size'), days_with_data=('n_images', lambda v: int((v > 0).sum())),
                              trigger_days=('triggers_50mm', 'sum'), max_daily_mm=('lga_mean_mm', 'max'),
                              days_over_30mm=('lga_mean_mm', lambda v: int((v >= 30).sum())))
summ.to_csv(f'{TAB}/task10b_season_summary.csv')
print(summ.to_string()); print(se.loc[se.triggers_50mm, ['date', 'lga_mean_mm']].to_string())
json.dump(dict(product=IMERG, note='Half-hourly IMERG V07 in Earth Engine; precipitation in mm/hr, x0.5 h per image',
               day_definition='Africa/Lagos calendar day (UTC+1)', spatial='mean of 1 km-sampled IMERG pixels over the LGA polygon',
               threshold_mm_24h=THRESH,
               dashboard_threshold_source='dashboard/app.py: THRESHOLD_24H = 50.0, labelled "50mm/day extreme-rainfall threshold from CHIRPS climatology"; '
                                          'NB03 defines extreme_rain_freq as CHIRPS days > 50 mm (fixed value, not derived from a statistic)',
               dashboard_comparison='activated = 24 h total >= 50 mm; when activated, High/Very High zones are flagged as a whole (no per-pixel interaction)'),
          open(f'{TAB}/task10b_notes.json', 'w'), indent=1)
