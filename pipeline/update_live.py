"""Live feed for the web dashboard: writes site/data/live.json.

Runs every 30 minutes in GitHub Actions (.github/workflows/dashboard.yml).
Every source is optional: if one fails, the others are still written and the
page shows which source is missing.

1. Open-Meteo forecast (no key): hourly rain at the LGA centre, 2 days back and
   3 days ahead. The browser also asks Open-Meteo directly, so the page is
   fresh even between runs.
2. NASA GPM IMERG Early Run (half-hourly, about 4-6 h behind real time).
   Needs a free NASA Earthdata token in the EARTHDATA_TOKEN secret.
3. Lagos airport weather report (METAR, station DNMM, Ikeja), from the
   NOAA Aviation Weather Center. Says whether rain is falling now; it does
   not give rain amounts.
"""
import datetime as dt, json, os, re
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'site', 'data')
UA = {'User-Agent': 'GeoAID-flood-dashboard/1.0 (+https://github.com/Dexsholex/GeoAID-Lagos-FloodRisk)'}
now = dt.datetime.now(dt.timezone.utc)
out = dict(generated_utc=now.strftime('%Y-%m-%dT%H:%MZ'), sources={})
CENTRE = (6.462, 3.272)   # Amuwo Odofin LGA, the point the page's status line uses

# 1. Open-Meteo
try:
    r = requests.get('https://api.open-meteo.com/v1/forecast', headers=UA, timeout=60, params=dict(
        latitude=CENTRE[0], longitude=CENTRE[1], hourly='precipitation,precipitation_probability',
        past_days=2, forecast_days=3, timezone='Africa/Lagos'))
    r.raise_for_status()
    h = r.json()['hourly']
    out['forecast'] = dict(time=h['time'], mm=h['precipitation'], prob=h['precipitation_probability'])
    out['sources']['open_meteo'] = dict(ok=True, fetched_utc=out['generated_utc'])
except Exception as e:
    out['sources']['open_meteo'] = dict(ok=False, error=f'{type(e).__name__}: {e}'[:300])

# 2. NASA IMERG Early Run, half-hourly, LGA box (OPeNDAP subset)
token = os.environ.get('EARTHDATA_TOKEN')
if token:
    try:
        base = 'https://gpm1.gesdisc.eosdis.nasa.gov'
        files = []
        for d in (now - dt.timedelta(days=1), now):
            doy = d.strftime('%Y/%j')
            html = requests.get(f'{base}/data/GPM_L3/GPM_3IMERGHHE.07/{doy}/', headers=UA, timeout=60).text
            files += [(doy, f) for f in sorted(set(re.findall(r'(3B-HHR-E\.MS\.MRG\.3IMERG\.[^"<>]+?\.HDF5)(?!\.)', html)))]
        files = files[-48:]                     # last 24 hours of half-hour files
        # grid: 0.1 deg, lon index 0 at -179.95, lat index 0 at -89.95; Amuwo Odofin box
        sub = '[0:0][1831:1833][964:965]'
        series = []
        auth = {**UA, 'Authorization': f'Bearer {token}'}
        for doy, f in files:
            url = f'{base}/opendap/hyrax/GPM_L3/GPM_3IMERGHHE.07/{doy}/{f}.ascii?Grid_precipitation{sub}'
            txt = requests.get(url, headers=auth, timeout=60).text
            vals = [float(v) for row in re.findall(r'^\s*(?:Grid_precipitation)?\[\d+\]\[\d+\],\s*(.+)$', txt, re.M)
                    for v in row.split(',')]
            vals = [v for v in vals if v >= 0]
            start = re.search(r'\.(\d{8})-S(\d{6})', f).groups()
            if vals:
                series.append(dict(start_utc=dt.datetime.strptime(''.join(start), '%Y%m%d%H%M%S').strftime('%Y-%m-%dT%H:%MZ'),
                                   mm=round(sum(vals) / len(vals) * 0.5, 2)))   # mm/hr x 0.5 h
        if not series:
            raise RuntimeError('no values parsed from OPeNDAP responses')
        last = dt.datetime.strptime(series[-1]['start_utc'], '%Y-%m-%dT%H:%MZ').replace(tzinfo=dt.timezone.utc) + dt.timedelta(minutes=30)
        out['imerg'] = dict(series=series, last_end_utc=last.strftime('%Y-%m-%dT%H:%MZ'),
                            lag_hours=round((now - last).total_seconds() / 3600, 1),
                            total_3h=round(sum(s['mm'] for s in series[-6:]), 1),
                            total_24h=round(sum(s['mm'] for s in series[-48:]), 1))
        out['sources']['imerg_early'] = dict(ok=True, files=len(series))
    except Exception as e:
        out['sources']['imerg_early'] = dict(ok=False, error=f'{type(e).__name__}: {e}'[:300])
else:
    out['sources']['imerg_early'] = dict(ok=False, error='EARTHDATA_TOKEN not set')

# 3. METAR at Lagos airport (DNMM)
try:
    r = requests.get('https://aviationweather.gov/api/data/metar', headers=UA, timeout=60,
                     params=dict(ids='DNMM', format='json', hours=6))
    r.raise_for_status()
    obs = r.json()
    if obs:
        o = obs[0]
        wx = o.get('wxString') or ''
        out['airport'] = dict(station='DNMM (Murtala Muhammed Airport, Ikeja)', raw=o.get('rawOb'),
                              time_utc=o.get('reportTime'), temp_c=o.get('temp'), weather=wx,
                              raining=bool(re.search(r'(RA|DZ|SH|TS)', wx)))
    out['sources']['metar'] = dict(ok=bool(obs))
except Exception as e:
    out['sources']['metar'] = dict(ok=False, error=f'{type(e).__name__}: {e}'[:300])

json.dump(out, open(f'{DATA}/live.json', 'w'), separators=(',', ':'))
print({k: v.get('ok') for k, v in out['sources'].items()})
