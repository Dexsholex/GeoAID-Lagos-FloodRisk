# ══════════════════════════════════════════════════════════════════════════
# GeoAID — Geospatial AI-enabled Disaster Intelligence
# Mission Control Dashboard | Amuwo Odofin LGA, Lagos State
# ══════════════════════════════════════════════════════════════════════════
import streamlit as st
import pandas as pd
import numpy as np
import rasterio
import folium
import tempfile
from streamlit_folium import st_folium
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime, timedelta, timezone
import ee
import os
import time
import json

st.set_page_config(
    page_title="GeoAID // Amuwo Odofin",
    page_icon="🛰️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ── SIGNATURE VISUAL IDENTITY: dark terminal / mission-control aesthetic ────
# JetBrains Mono for that "written by someone who lives in a terminal" feel.
# Scanline glow, phosphor-green accents, glitch-in header — deliberately
# far from Streamlit's default light theme that every tutorial produces.
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;700;800&display=swap');

:root {
    --geo-bg: #0a0e14;
    --geo-panel: #10161f;
    --geo-border: #1e2733;
    --geo-green: #39ff9d;
    --geo-amber: #ffb454;
    --geo-red: #ff5c5c;
    --geo-blue: #5ccfe6;
    --geo-text: #b3c2d1;
    --geo-text-dim: #5c6b7a;
}

html, body, [class*="css"] {
    font-family: 'JetBrains Mono', monospace !important;
    background-color: var(--geo-bg);
}

.stApp {
    background: radial-gradient(ellipse at top left, #0d1420 0%, #0a0e14 60%);
}

/* Scanline overlay — subtle CRT feel without being distracting */
.stApp::before {
    content: "";
    position: fixed;
    top: 0; left: 0; right: 0; bottom: 0;
    background: repeating-linear-gradient(
        0deg, rgba(255,255,255,0.012) 0px, transparent 1px,
        transparent 2px, rgba(255,255,255,0.012) 3px
    );
    pointer-events: none;
    z-index: 9999;
}

h1, h2, h3 { font-family: 'JetBrains Mono', monospace !important; letter-spacing: -0.5px; }

/* Header block */
.geo-header {
    border: 1px solid var(--geo-border);
    background: linear-gradient(135deg, #10161f 0%, #0d1420 100%);
    border-radius: 4px;
    padding: 20px 28px;
    margin-bottom: 18px;
    position: relative;
    overflow: hidden;
}
.geo-header::after {
    content: ""; position: absolute; top: 0; left: -100%;
    width: 60%; height: 2px; background: var(--geo-green);
    box-shadow: 0 0 12px 2px var(--geo-green);
    animation: scanbar 4s linear infinite;
}
@keyframes scanbar { 0% {left: -60%;} 100% {left: 110%;} }

.geo-tag {
    display: inline-block; padding: 2px 10px; border-radius: 3px;
    font-size: 11px; font-weight: 700; letter-spacing: 1.5px;
    border: 1px solid var(--geo-green); color: var(--geo-green);
    background: rgba(57,255,157,0.07);
    text-transform: uppercase;
}
.geo-tag.amber { border-color: var(--geo-amber); color: var(--geo-amber); background: rgba(255,180,84,0.07); }
.geo-tag.red   { border-color: var(--geo-red);   color: var(--geo-red);   background: rgba(255,92,92,0.07); }

.geo-title { font-size: 30px; font-weight: 800; color: #eef4fa; margin: 8px 0 2px 0; }
.geo-subtitle { color: var(--geo-text-dim); font-size: 13px; letter-spacing: 0.3px; }

/* Metric cards */
.geo-metric {
    border: 1px solid var(--geo-border); background: var(--geo-panel);
    border-radius: 4px; padding: 16px 18px; height: 100%;
    transition: border-color 0.2s ease;
}
.geo-metric:hover { border-color: var(--geo-green); }
.geo-metric-label { color: var(--geo-text-dim); font-size: 11px; letter-spacing: 1px;
    text-transform: uppercase; margin-bottom: 6px; }
.geo-metric-value { color: #eef4fa; font-size: 26px; font-weight: 700; line-height: 1.1; }
.geo-metric-sub { color: var(--geo-text-dim); font-size: 11px; margin-top: 4px; }

/* Terminal boot log */
.geo-terminal {
    background: #05070b; border: 1px solid var(--geo-border); border-radius: 4px;
    padding: 14px 18px; font-size: 12.5px; color: var(--geo-green);
    line-height: 1.9; box-shadow: inset 0 0 20px rgba(57,255,157,0.03);
}
.geo-terminal .dim { color: var(--geo-text-dim); }
.geo-terminal .warn { color: var(--geo-amber); }

/* Sidebar */
section[data-testid="stSidebar"] {
    background: #0d1420; border-right: 1px solid var(--geo-border);
}

/* Tabs */
.stTabs [data-baseweb="tab"] {
    font-family: 'JetBrains Mono', monospace; font-size: 13px;
    color: var(--geo-text-dim);
}
.stTabs [aria-selected="true"] { color: var(--geo-green) !important; }

/* Blinking live dot */
.livedot {
    height: 8px; width: 8px; background-color: var(--geo-green);
    border-radius: 50%; display: inline-block; margin-right: 6px;
    box-shadow: 0 0 6px var(--geo-green);
    animation: pulse 1.4s infinite;
}
@keyframes pulse { 0%,100% {opacity:1;} 50% {opacity:0.25;} }

footer, #MainMenu { visibility: hidden; }

/* Shrink and mute tile attribution — kept for licence compliance,
   but out of the way */
.leaflet-control-attribution {
    font-size: 8px !important;
    opacity: 0.45;
    background: rgba(10,14,20,0.7) !important;
    padding: 1px 4px !important;
    max-width: 60vw;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}
.leaflet-control-attribution a { color: #5c6b7a !important; }

/* Mobile: stack metric cards, shrink header type */
@media (max-width: 768px) {
    .geo-title { font-size: 21px; }
    .geo-subtitle { font-size: 11px; }
    .geo-metric-value { font-size: 19px; }
    .geo-metric { padding: 11px 13px; }
    .geo-tag { font-size: 9px; padding: 2px 7px; }
    .stTabs [data-baseweb="tab"] { font-size: 11px; }
    section[data-testid="stSidebar"] { width: 100% !important; }
}

</style>
""", unsafe_allow_html=True)




# ── PROJECT PATHS ─────────────────────────────────────────────────────────────
PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR    = os.path.join(PROJECT_DIR, "data")
OUTPUTS_DIR = os.path.join(PROJECT_DIR, "outputs")
MODELS_DIR  = os.path.join(PROJECT_DIR, "models")
FIGURES_DIR = os.path.join(OUTPUTS_DIR, "figures")
REV_DIR     = os.path.join(PROJECT_DIR, "revision")
SITE_META   = os.path.join(PROJECT_DIR, "site", "data", "meta.json")
LR_OOF      = os.path.join(REV_DIR, "data", "oof_susceptibility_lr.tif")
RF_OOF      = os.path.join(REV_DIR, "data", "oof_susceptibility_rf.tif")
RAIN_CACHE  = os.path.join(tempfile.gettempdir(), "geoaid_last_rainfall.json")

@st.cache_data
def load_meta():
    """LR coefficients, scaler and WorldPop totals by class, written by
    pipeline/build_static.py (shared with the web dashboard)."""
    with open(SITE_META) as f:
        return json.load(f)

@st.cache_data
def load_boundary():
    with open(os.path.join(DATA_DIR, "amuwo_odofin_boundary.geojson")) as f:
        return json.load(f)

@st.cache_data
def load_risk_raster():
    # Logistic Regression out-of-fold map (revised paper): band 2 = class 1-4
    with rasterio.open(LR_OOF) as src:
        c = src.read(2)
        return np.where(c < 0, 0, c).astype(int), src.transform, src.bounds

@st.cache_data
def load_rf_raster():
    # Random Forest out-of-fold map, shown only for comparison
    with rasterio.open(RF_OOF) as src:
        c = src.read(2)
        return np.where(c < 0, 0, c).astype(int)

@st.cache_data
def load_wetland_mask():
    # ESA WorldCover herbaceous wetland (90) or mangroves (95) in the lulc band:
    # land cover with no training labels, so scores there are extrapolated
    with rasterio.open(os.path.join(REV_DIR, "data", "aligned_feature_stack_100m.tif")) as src:
        lulc = src.read(list(src.descriptions).index('lulc') + 1)
    return np.isin(lulc, [90, 95])

@st.cache_data
def load_probability_raster():
    with rasterio.open(LR_OOF) as src:
        return src.read(1), src.bounds

@st.cache_data
def load_exposure_tables():
    schools   = pd.read_csv(os.path.join(OUTPUTS_DIR, "schools_risk_exposure.csv"))
    health    = pd.read_csv(os.path.join(OUTPUTS_DIR, "health_risk_exposure.csv"))
    roads     = pd.read_csv(os.path.join(OUTPUTS_DIR, "roads_risk_exposure.csv"))
    # re-class every facility on the LR out-of-fold map
    tiers, T, _ = load_risk_raster()
    names = {0: 'Not scored', 1: 'Low', 2: 'Moderate', 3: 'High', 4: 'Very High'}
    for d in (schools, health, roads):
        r, c = rasterio.transform.rowcol(T, d.longitude.values, d.latitude.values)
        r, c = np.clip(r, 0, tiers.shape[0] - 1), np.clip(c, 0, tiers.shape[1] - 1)
        d['risk_tier'] = tiers[r, c]
        d['risk_label'] = d['risk_tier'].map(names)
    pbc = load_meta()['pop_by_class']
    pop = pd.DataFrame({'tier': list(pbc), 'population': list(pbc.values())})
    return schools, health, roads, pop

@st.cache_data
def load_feature_stack():
    """Loads the 14 resampled feature rasters for point-level SHAP queries."""
    with rasterio.open(os.path.join(REV_DIR, "data", "aligned_feature_stack_100m.tif")) as src:
        d = src.read().astype(np.float32)
        d[d == src.nodata] = np.nan
        return np.moveaxis(d, 0, -1), src.transform, list(src.descriptions)

@st.cache_resource
def lr_contributions(fvals):
    """Contribution of each layer to the Logistic Regression score at one
    cell: coefficient x standardised value. Positive pushes towards flood."""
    m = load_meta()
    z = (fvals - np.array(m['scaler_mean'])) / np.array(m['scaler_scale'])
    return np.array(m['coef']) * z, z

@st.cache_data
def load_lr_coefficients():
    d = pd.read_csv(os.path.join(REV_DIR, "tables", "task9a_lr_coefficients.csv"))
    return d[d.Feature != 'const']

GPM_COLLECTION = "NASA/GPM_L3/IMERG_V07"   # half-hourly, precipitation in mm/hr


def init_gee():
    """Connect to Earth Engine with the service account in Streamlit secrets.

    Only a success is cached. A failed attempt is retried on the next page
    load, so one bad start does not leave the app offline until a reboot.
    """
    if st.session_state.get("gee_ready"):
        return True
    try:
        sa = st.secrets["gee_service_account"]
        key_json = sa["private_key_json"]
        project = sa.get("project") or json.loads(key_json).get("project_id")
        credentials = ee.ServiceAccountCredentials(sa["client_email"], key_data=key_json)
        ee.Initialize(credentials, project=project)
        st.session_state["gee_ready"] = True
        return True
    except Exception as e:
        print(f"[GeoAID] Earth Engine init failed: {type(e).__name__}: {e}")
        return False


@st.cache_data(ttl=1800)  # refresh every 30 min
def fetch_live_rainfall(gee_ready):
    """24 h and 72 h GPM IMERG rainfall over Amuwo Odofin (Layer 2 activation).

    IMERG reaches Earth Engine hours to more than a day after it falls, so
    the windows end at the newest image available, not at the clock time.
    Windows ending "now" would usually contain no images and read 0 mm
    even after heavy rain.
    """
    if not gee_ready:
        return None
    try:
        geom = ee.FeatureCollection(load_boundary()).geometry()
        gpm = ee.ImageCollection(GPM_COLLECTION).filterBounds(geom)
        latest = gpm.sort('system:time_start', False).first()
        latest_ms = ee.Number(latest.get('system:time_start')).getInfo()
        end = ee.Date(latest_ms).advance(30, 'minute')   # end of the last half-hour

        def window_sum(hours):
            win = gpm.filterDate(end.advance(-hours, 'hour'), end).select('precipitation')
            if win.size().getInfo() == 0:   # an empty sum has no bands and errors
                return 0.0
            img = win.sum().multiply(0.5)   # mm/hr x 0.5 h
            val = img.reduceRegion(ee.Reducer.mean(), geom, 500,
                                   bestEffort=True).getInfo()
            return val.get('precipitation', 0.0) or 0.0

        latest_dt = datetime.fromtimestamp(latest_ms / 1000, tz=timezone.utc)
        lag_h = (datetime.now(timezone.utc) - latest_dt).total_seconds() / 3600
        last_wat = (latest_dt + timedelta(minutes=30) + timedelta(hours=1)).strftime('%Y-%m-%d %H:%M')
        out = {'r24': window_sum(24), 'r72': window_sum(72),
               'last': last_wat, 'lag_h': lag_h}
        try:
            with open(RAIN_CACHE, 'w') as f:
                json.dump(out, f)
        except OSError:
            pass
        return out
    except Exception as e:
        print(f"[GeoAID] fetch_live_rainfall failed: {type(e).__name__}: {e}")
        return None


def boot_sequence():
    """Fake terminal boot log on first load — the signature nerd flourish."""
    if "booted" in st.session_state:
        return
    lines = [
        ("$ geoaid --init --lga=amuwo_odofin", ""),
        ("[OK] loading oof_susceptibility_lr.tif ........ 0.639 ROC-AUC (5x5 spatial CV)", ""),
        ("[OK] loading aligned_feature_stack_100m.tif ... 14 features", ""),
        ("[..] establishing GEE session (ee-festac) .......", "dim"),
        ("[OK] querying GPM IMERG live rainfall window ....", ""),
        ("[OK] exposure layer ............................ WorldPop 2020, OSM facilities", "warn"),
        ("$ dashboard ready", ""),
    ]
    box = st.empty()
    rendered = ""
    for text, cls in lines:
        rendered += f'<span class="{cls}">{text}</span><br>'
        box.markdown(f'<div class="geo-terminal">{rendered}</div>', unsafe_allow_html=True)
        time.sleep(0.15)
    time.sleep(0.4)
    box.empty()
    st.session_state["booted"] = True

boot_sequence()


# ── PLAIN-LANGUAGE TRANSLATION ────────────────────────────────────────────────
# Maps each conditioning factor to what it physically means on the ground,
# with the direction of effect. Used to assemble explanations from SHAP
# output without any generative model in the loop.

FEATURE_PLAIN = {
    'ndvi': {
        'high': "the area has good vegetation cover, which helps absorb rainfall",
        'low':  "the ground is mostly concrete and rooftops with very little greenery, "
                "so rain runs off instead of soaking in"
    },
    'elevation': {
        'high': "the land sits relatively high, so water drains away from it",
        'low':  "the land is low-lying, so water collects here rather than draining away"
    },
    'distance_to_drainage': {
        'high': "the area is far from surface water such as the lagoon, creeks or ponds",
        'low':  "the area sits close to surface water such as the lagoon, creeks or ponds"
    },
    'soil_permeability': {
        'high': "the soil is sandy and absorbs water reasonably well",
        'low':  "the soil is clay-heavy and absorbs water poorly, so rain sits on the surface"
    },
    'twi': {
        'high': "the terrain shape causes water to collect and stay here",
        'low':  "the terrain shape allows water to move through rather than pool"
    },
    'slope': {
        'high': "the ground slopes enough for water to run off",
        'low':  "the ground is almost flat, so water has nowhere to run to"
    },
    'flow_accumulation': {
        'high': "water from a large surrounding area drains through this point",
        'low':  "little water from elsewhere flows through this point"
    },
    'lulc': {
        'high': "the land is heavily built up",
        'low':  "the land is less densely built"
    },
    'curvature': {
        'high': "the ground curves outward, shedding water",
        'low':  "the ground forms a hollow where water gathers"
    },
    'aspect': {
        'high': "the slope faces a direction that affects how water moves across it",
        'low':  "the slope faces a direction that affects how water moves across it"
    },
    'mean_annual_rainfall': {
        'high': "the area receives heavy rainfall each year",
        'low':  "the area receives comparatively less rainfall each year"
    },
    'mean_rainy_days': {
        'high': "rain falls on many days through the year",
        'low':  "rain falls on fewer days through the year"
    },
    'extreme_rain_freq': {
        'high': "very heavy downpours happen often here",
        'low':  "very heavy downpours are less frequent here"
    },
    'gpm_antecedent_rainfall': {
        'high': "the ground is often already soaked before a storm arrives",
        'low':  "the ground is usually drier before a storm arrives"
    },
}

FEATURE_LABEL = {
    'elevation': 'the height of the land', 'slope': 'the steepness of the ground',
    'flow_accumulation': 'the water draining in from around it', 'twi': 'the terrain wetness index',
    'curvature': 'the curvature of the ground', 'mean_annual_rainfall': 'yearly rainfall',
    'mean_rainy_days': 'the number of rainy days a year', 'extreme_rain_freq': 'how often very heavy rain falls',
    'ndvi': 'vegetation cover', 'soil_permeability': 'how well the soil drains',
    'distance_to_drainage': 'the distance to surface water',
    'gpm_antecedent_rainfall': 'rain in the days before past storms',
}

DISPLAY_NAME = {
    'elevation': 'Elevation', 'slope': 'Slope', 'aspect': 'Aspect',
    'flow_accumulation': 'Flow accumulation', 'twi': 'Topographic wetness index',
    'curvature': 'Curvature', 'mean_annual_rainfall': 'Mean annual rainfall',
    'mean_rainy_days': 'Rainy days per year', 'extreme_rain_freq': 'Extreme rain frequency',
    'lulc': 'Land cover', 'ndvi': 'NDVI (vegetation)', 'soil_permeability': 'Soil permeability',
    'distance_to_drainage': 'Distance to surface water',
    'gpm_antecedent_rainfall': 'GPM antecedent rainfall',
}

TIER_PLAIN = {
    1: ("Low risk", "This spot is in the least flood-prone quarter of the mapped land in Amuwo Odofin."),
    2: ("Moderate risk", "This spot is less flood-prone than most of the LGA (the second-lowest quarter)."),
    3: ("High risk", "This spot is more flood-prone than most of the LGA (the second-highest quarter)."),
    4: ("Very high risk", "This spot is in the most flood-prone quarter of the mapped land in Amuwo Odofin."),
}

TIER_NAME = {1: 'Low', 2: 'Moderate', 3: 'High', 4: 'Very High'}

TIER_ADVICE = {
    1: "No special precautions needed beyond normal rainy-season care.",
    2: "Keep drains around the property clear before the rainy season starts.",
    3: "Clear nearby drains before the rains, avoid parking in low spots, "
       "and keep an eye on rainfall warnings.",
    4: "Clear nearby drains before the rains, keep valuables raised off the floor, "
       "plan a route out that avoids the canal, and pay close attention to "
       "rainfall warnings.",
}

def explain_plain(tier, shap_row, z, feature_names, top_n=3):
    """
    Assembles a plain-language explanation from the LR contributions.
    shap_row: contribution per layer (positive pushes towards flood);
    z: the cell's standardised values, which decide "high" or "low".
    Deterministic, no generative model involved.
    """
    if tier == 0:
        return "No risk classification is available for this exact spot.", []

    label, opener = TIER_PLAIN[int(tier)]

    # the layers that push this spot towards its own class
    towards = shap_row if tier >= 3 else -shap_row
    order = [i for i in np.argsort(-towards)[:top_n] if towards[i] > 0]
    reasons = []
    for i in order:
        name = feature_names[i]
        if name not in FEATURE_PLAIN or name in ('aspect', 'lulc'):
            continue
        reasons.append(f"{FEATURE_LABEL[name]} is {'higher' if z[i] > 0 else 'lower'} than the LGA average")

    if reasons:
        body = opener + " In the model, the main reasons are that " + reasons[0]
        if len(reasons) > 1:
            body += ", " + ", ".join(reasons[1:-1] + [f"and {reasons[-1]}"]) \
                    if len(reasons) > 2 else f", and {reasons[1]}"
        body += "."
    else:
        body = opener

    return body, [(feature_names[i], float(shap_row[i])) for i in order]



# ── HEADER ─────────────────────────────────────────────────────────────────
gee_ready = init_gee()
WAT = timezone(timedelta(hours=1))
now_wat = datetime.now(WAT).strftime("%Y-%m-%d %H:%M")
now_utc = datetime.now(timezone.utc).strftime("%H:%M")
now_str = f"{now_wat} WAT ({now_utc} UTC)"

st.markdown(f"""
<div class="geo-header">
    <span class="geo-tag">GeoAID v1.1</span>
    <span class="geo-tag amber">LAYER 1·2·3 ACTIVE</span>{'<span class="geo-tag"><span class="livedot"></span>LIVE RAINFALL CONNECTED</span>' if gee_ready else ''}
    <div class="geo-title">GeoAID // Amuwo Odofin Flood Intelligence</div>
    <div class="geo-subtitle">Geospatial AI-enabled Disaster Intelligence — Structural Susceptibility · Rainfall Activation · Exposure Assessment</div>
    <div class="geo-subtitle" style="margin-top:6px;">Session time: {now_utc} · Logistic Regression (14 factors), out-of-fold map · Master of Information Technology project, Miva Open University</div>
</div>
""", unsafe_allow_html=True)




# ── LOAD DATA ─────────────────────────────────────────────────────────────────
risk_tiers, tier_transform, tier_bounds = load_risk_raster()
proba_map, _ = load_probability_raster()
schools_df, health_df, roads_df, pop_df = load_exposure_tables()
coef_df = load_lr_coefficients()

total_pop = pop_df['population'].sum()
mapped_pop = pop_df.loc[pop_df['tier'] != 'Not scored', 'population'].sum()
vhigh_pop = pop_df.loc[pop_df['tier'] == 'Very High', 'population'].sum()
high_pop  = pop_df.loc[pop_df['tier'] == 'High', 'population'].sum()
at_risk_pop = vhigh_pop + high_pop
schools_at_risk = schools_df['risk_label'].isin(['High', 'Very High']).sum()
health_at_risk  = health_df['risk_label'].isin(['High', 'Very High']).sum()
roads_at_risk   = roads_df['risk_label'].isin(['High', 'Very High']).sum()

# ── METRIC ROW ─────────────────────────────────────────────────────────────
# Split 3 + 2 so cards stay readable on mobile rather than crushing
# five columns into a phone-width viewport.
row1 = st.columns(3)
row2 = st.columns(2)
cols = list(row1) + list(row2)

metrics = [
    (cols[0], "SPATIAL CV ROC-AUC", "0.639", "NDVI alone 0.638 · relative ranking only"),
    (cols[1], "POP. ON HIGH + VERY HIGH", f"{at_risk_pop:,.0f}",
     f"{at_risk_pop/total_pop*100:.1f}% of {total_pop:,.0f} in the LGA "
     f"({at_risk_pop/mapped_pop*100:.1f}% of people on mapped cells)"),
    (cols[2], "SCHOOLS EXPOSED", f"{schools_at_risk} / {len(schools_df)}",
     "High + Very High tier"),
    (cols[3], "HEALTH FACILITIES", f"{health_at_risk} / {len(health_df)}",
     "High + Very High tier"),
    (cols[4], "MAJOR ROAD WAYS", f"{roads_at_risk} / {len(roads_df)}",
     "High + Very High tier"),
]
for col, label, val, sub in metrics:
    col.markdown(f"""
    <div class="geo-metric">
        <div class="geo-metric-label">{label}</div>
        <div class="geo-metric-value">{val}</div>
        <div class="geo-metric-sub">{sub}</div>
    </div>
    """, unsafe_allow_html=True)
    

st.write("")




# ── SIDEBAR ────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown('<span class="geo-tag">CONTROL PANEL</span>', unsafe_allow_html=True)
    st.write("")
    view_mode = st.radio(
        "AUDIENCE MODE",
        ["Technical (NEMA/LASEMA)", "Plain Language (Community)"],
        label_visibility="visible"
    )
    st.markdown("---")
    
    show_infra = st.multiselect(
        "OVERLAY INFRASTRUCTURE",
        ["Schools", "Health Facilities", "Roads"],
        default=["Schools", "Health Facilities", "Roads"]
    )
    st.markdown("---")
    st.markdown(f'<span class="geo-metric-label">DATA SOURCES</span>', unsafe_allow_html=True)
    st.caption("SRTM · CHIRPS · Sentinel-1/2 · ESA WorldCover · JRC GSW · GPM IMERG · WorldPop · OSM")
    st.markdown("---")
    st.caption("github.com/Dexsholex/GeoAID-Lagos-FloodRisk")

# ── MAIN TABS ──────────────────────────────────────────────────────────────
tab1, tab2, tab3, tab4 = st.tabs([
    "◆ STRUCTURAL RISK MAP",
    "◆ LIVE RAINFALL ACTIVATION",
    "◆ EXPLAINABILITY",
    "◆ DISASTER INTELLIGENCE"
])




# ── TAB 1: STRUCTURAL RISK MAP ────────────────────────────────────────────────
with tab1:
    plain = view_mode.startswith("Plain")
    feat_stack, feat_transform, feat_names = load_feature_stack()

    map_choice = st.radio("MAP", ["Logistic Regression (out-of-fold)",
                                  "Random Forest (out-of-fold), for comparison"], horizontal=True)
    show_rf = map_choice.startswith("Random")
    if show_rf:
        st.caption("The two maps put 48.8% of cells in the same class. "
                   "Clicking a spot still explains the Logistic Regression map.")
    shown_tiers = load_rf_raster() if show_rf else risk_tiers
    wet = load_wetland_mask()

    left, right = st.columns([2.3, 1])

    with left:
        clat = (tier_bounds.top + tier_bounds.bottom) / 2
        clon = (tier_bounds.left + tier_bounds.right) / 2

        m = folium.Map(location=[clat, clon], zoom_start=13, tiles=None)

        # ── Basemaps ──────────────────────────────────────────────────────
        folium.TileLayer("CartoDB dark_matter", name="Dark (default)",
                          control=True).add_to(m)
        folium.TileLayer("OpenStreetMap", name="OpenStreetMap (streets & buildings)",
                          control=True).add_to(m)
        folium.TileLayer(
            tiles="https://server.arcgisonline.com/ArcGIS/rest/services/"
                  "World_Imagery/MapServer/tile/{z}/{y}/{x}",
            attr="Esri, Maxar, Earthstar Geographics",
            name="Satellite imagery (Esri)", control=True
        ).add_to(m)

        folium.GeoJson(
            load_boundary(),
            name="Amuwo Odofin boundary",
            style_function=lambda x: {
                'color': '#ff2d2d', 'weight': 3,
                'fillOpacity': 0, 'dashArray': '6,4'
            }
        ).add_to(m)

        # ── Risk tier overlay as RGBA ─────────────────────────────────────
        rgba = np.zeros((*risk_tiers.shape, 4), dtype=np.uint8)
        palette = {1: (57, 255, 157), 2: (255, 180, 84),
                   3: (255, 140, 66), 4: (255, 92, 92)}
        for t, (r, g, b) in palette.items():
            mask = shown_tiers == t
            rgba[mask] = [r, g, b, 165]

        folium.raster_layers.ImageOverlay(
            image=rgba,
            bounds=[[tier_bounds.bottom, tier_bounds.left],
                    [tier_bounds.top, tier_bounds.right]],
            name="Relative susceptibility", opacity=0.75
        ).add_to(m)

        # wetland / mangrove cells: diagonal hatch drawn on a 6x finer image
        k = 6
        big = np.kron(wet, np.ones((k, k), dtype=bool))
        yy, xx = np.indices(big.shape)
        stripe = big & (((xx + yy) % k) == 0)
        hatch = np.zeros((*big.shape, 4), dtype=np.uint8)
        hatch[stripe] = [235, 240, 245, 230]
        folium.raster_layers.ImageOverlay(
            image=hatch,
            bounds=[[tier_bounds.bottom, tier_bounds.left],
                    [tier_bounds.top, tier_bounds.right]],
            name="Wetland or mangrove (no training labels)", opacity=1
        ).add_to(m)

        # ── Infrastructure markers ────────────────────────────────────────
        marker_cfg = [
            ("Schools", schools_df, "graduation-cap", "Schools"),
            ("Health Facilities", health_df, "plus-square", "Health facilities"),
            ("Roads", roads_df, "road", "Major roads"),
        ]
        tier_hex = {1: '#39ff9d', 2: '#ffb454', 3: '#ff8c42', 4: '#ff5c5c', 0: '#888888'}

        for label, df, icon, layer_name in marker_cfg:
            if label not in show_infra:
                continue
            if 'longitude' not in df.columns:
                st.warning(f"{label}: coordinates missing — re-run NB09 export.")
                continue
            fg = folium.FeatureGroup(name=layer_name, show=True)
            for _, row in df.iterrows():
                tier = int(row.get('risk_tier', 0))
                popup_html = (
                    f"<b>{row.get('name','Unnamed')}</b><br>"
                    f"{TIER_PLAIN.get(tier, ('Unclassified',''))[0]}<br>"
                    f"<span style='font-size:11px;color:#666;'>"
                    f"{row['latitude']:.5f}, {row['longitude']:.5f}</span>"
                )
                folium.CircleMarker(
                    location=[row['latitude'], row['longitude']],
                    radius=5, color='#ffffff', weight=1,
                    fill=True, fill_color=tier_hex.get(tier, '#888888'),
                    fill_opacity=0.9, popup=folium.Popup(popup_html, max_width=250)
                ).add_to(fg)
            fg.add_to(m)

        folium.LayerControl(collapsed=True).add_to(m)

        map_state = st_folium(m, use_container_width=True, height=560,
                               returned_objects=["last_clicked"])

    # ── Click-to-query panel ──────────────────────────────────────────────
    with right:
        st.markdown("**Query a location**")
        st.caption("Click anywhere on the map to see why that spot carries its rating.")

        clicked = map_state.get("last_clicked") if map_state else None

        if clicked:
            qlon, qlat = clicked["lng"], clicked["lat"]
            row, col = rasterio.transform.rowcol(tier_transform, qlon, qlat)

            in_bounds = (0 <= row < risk_tiers.shape[0] and
                         0 <= col < risk_tiers.shape[1])

            if not in_bounds:
                st.warning("That point falls outside the study area.")
            else:
                tier = int(risk_tiers[row, col])
                fvals = feat_stack[row, col, :]

                if tier == 0 or np.isnan(fvals).any():
                    st.info("No risk classification available for this exact spot. "
                            "Try clicking slightly inland.")
                else:
                    sv, z = lr_contributions(fvals.astype(float))
                    prob = float(proba_map[row, col])
                    text, top = explain_plain(tier, sv, z, feat_names)
                    label, _ = TIER_PLAIN[tier]
                    colour = tier_hex[tier]

                    st.markdown(f"""<div class="geo-metric" style="border-color:{colour};">
                        <div class="geo-metric-label">CLASSIFICATION</div>
                        <div class="geo-metric-value" style="color:{colour};">{label}</div>
                        <div class="geo-metric-sub">{qlat:.5f}, {qlon:.5f}</div>
                    </div>""", unsafe_allow_html=True)
                    if wet[row, col]:
                        st.caption("Wetland or mangrove: no training labels here; scores are extrapolated.")
                    st.write("")

                    if plain:
                        st.markdown(f"##### What this means")
                        st.write(text)
                        st.markdown("##### What you can do")
                        st.write(TIER_ADVICE[tier])
                    else:
                        st.metric("Out-of-fold score (relative, not a probability)", f"{prob:.3f}")
                        st.markdown("**Top contributions (coefficient × standardised value)**")
                        for fname, val in top:
                            arrow = "↑" if val > 0 else "↓"
                            st.write(f"{DISPLAY_NAME.get(fname, fname)} {arrow} {val:+.4f}")
                        st.caption(text)
        else:
            st.info("No location selected yet.")

        st.markdown("---")
        st.markdown("**Relative susceptibility (quartiles)**")
        st.caption("Each class holds about a quarter of mapped land. "
                   "This is a ranking, not a flood forecast.")
        for t in [4, 3, 2, 1]:
            st.markdown(f"""<div style="display:flex;align-items:center;margin-bottom:5px;">
                <div style="width:13px;height:13px;background:{tier_hex[t]};
                border-radius:2px;margin-right:8px;"></div>
                <span style="color:#b3c2d1;font-size:13px;">{TIER_NAME[t]}</span>
                </div>""", unsafe_allow_html=True)
        st.markdown("""<div style="display:flex;align-items:center;margin-top:8px;">
            <div style="width:13px;height:13px;border:1px solid #b3c2d1;margin-right:8px;
            background:repeating-linear-gradient(45deg,#b3c2d1 0 1px,transparent 1px 4px);"></div>
            <span style="color:#b3c2d1;font-size:13px;">Wetland or mangrove (WorldCover 90/95)</span>
            </div>""", unsafe_allow_html=True)
        st.caption("No training labels here; scores are extrapolated.")
        
        
        
        
# ── TAB 2: LIVE RAINFALL ACTIVATION (LAYER 2) ────────────────────────────────
with tab2:
    st.markdown("### Prototype rainfall alert")
    st.markdown("**Prototype rainfall alert: LGA-mean GPM IMERG rainfall ≥ 50 mm in 24 h. "
                "Not a flood forecast; tested on four past events only.**")
    st.caption("Connects the static structural susceptibility map to current rainfall "
               "conditions via NASA GPM IMERG. The data is half-hourly, but it reaches "
               "Earth Engine with a delay of several hours to about a day.")

    rainfall = fetch_live_rainfall(gee_ready)

    if rainfall is None and os.path.exists(RAIN_CACHE):
        with open(RAIN_CACHE) as f:
            rainfall = json.load(f)
        st.markdown('<div style="background:#2a313b;color:#c9d3dd;padding:10px 14px;'
                    'border-radius:6px;font-size:14px;">Live rainfall unavailable; showing '
                    f'the last cached values (up to {rainfall["last"]} WAT).</div>',
                    unsafe_allow_html=True)
        st.write("")
    if rainfall is None:
        st.markdown('<div style="background:#2a313b;color:#c9d3dd;padding:10px 14px;'
                    'border-radius:6px;font-size:14px;">Live rainfall unavailable, and no '
                    'cached values are held yet. The map and exposure figures are unaffected.</div>',
                    unsafe_allow_html=True)
        st.write("")
        r24 = r72 = None
    else:
        r24, r72 = rainfall['r24'], rainfall['r72']
        if rainfall.get('last'):
            st.caption(f"Totals for the 24 h and 72 h up to {rainfall['last']} WAT, the newest "
                       f"GPM IMERG data in Earth Engine ({rainfall['lag_h']:.0f} h behind real time).")

    THRESHOLD_24H = 50.0
    has_data = r24 is not None
    activated = has_data and r24 >= THRESHOLD_24H
    mm = lambda v: f"{v:.1f} mm" if v is not None else "no data"

    a1, a2, a3 = st.columns(3)
    a1.markdown(f"""<div class="geo-metric"><div class="geo-metric-label">24HR RAINFALL</div>
        <div class="geo-metric-value">{mm(r24)}</div>
        <div class="geo-metric-sub">Threshold: {THRESHOLD_24H:.0f}mm</div></div>""", unsafe_allow_html=True)
    a2.markdown(f"""<div class="geo-metric"><div class="geo-metric-label">72HR ACCUMULATION</div>
        <div class="geo-metric-value">{mm(r72)}</div>
        <div class="geo-metric-sub">Antecedent saturation proxy</div></div>""", unsafe_allow_html=True)
    status_color = "#ff5c5c" if activated else "#39ff9d" if has_data else "#6b7785"
    status_text = "ACTIVATED" if activated else "NOMINAL" if has_data else "NO DATA"
    a3.markdown(f"""<div class="geo-metric" style="border-color:{status_color};">
        <div class="geo-metric-label">ACTIVATION STATE</div>
        <div class="geo-metric-value" style="color:{status_color};">{status_text}</div>
        <div class="geo-metric-sub">High/Very High zones {'flagged' if activated else 'quiet' if has_data else 'not checked'}</div></div>""",
        unsafe_allow_html=True)

    st.write("")
    if activated:
        st.error(f"🚨 Structurally High/Very High risk zones are currently under active "
                 f"rainfall forcing ({r24:.1f}mm in 24hrs). Recommend field verification.")
    elif has_data:
        st.success("✓ No active rainfall forcing detected on structural risk zones.")

    
    
    
    
# ── TAB 3: EXPLAINABILITY ────────────────────────────────────────────────────
with tab3:
    plain = view_mode.startswith("Plain")

    if plain:
        st.markdown("### What makes an area flood")
        st.write("Across Amuwo Odofin, the strongest single factor is how much "
                 "greenery an area has. Places covered in concrete and rooftops, "
                 "with little vegetation, flood far more than places with open "
                 "ground and plants. After that, low-lying land and closeness to "
                 "surface water matter most.")
        st.info("Rainfall amount matters less than you might expect here. "
                "That is because rainfall is roughly the same across the whole "
                "LGA — what differs between one street and the next is the "
                "ground itself.")
    else:
        st.markdown("### Logistic Regression coefficients")
        st.caption("Change in log-odds per standard deviation of each layer, with 95% "
                   "confidence intervals. Negative: higher values lower the score.")

        cd = coef_df.assign(order=coef_df.coef_per_SD.abs(),
                            Feature=coef_df.Feature.map(lambda f: DISPLAY_NAME.get(f, f))).sort_values('order')
        fig = px.bar(cd, x='coef_per_SD', y='Feature', orientation='h', template="plotly_dark",
                     error_x=cd.CI95_high - cd.coef_per_SD, error_x_minus=cd.coef_per_SD - cd.CI95_low,
                     labels={'coef_per_SD': 'Change in log-odds per standard deviation', 'Feature': ''})
        fig.update_traces(marker_color='#5ccfe6')
        fig.update_layout(height=460, paper_bgcolor='#10161f',
                          plot_bgcolor='#10161f',
                          margin=dict(l=10, r=10, t=10, b=10))
        st.plotly_chart(fig, use_container_width=True)

        st.info("**NDVI dominates.** Vegetation cover has the largest coefficient: places "
                "with less greenery score higher. An NDVI-only model scores almost the same "
                "spatial ROC-AUC (0.638) as the full model (0.639).")

        col1, col2 = st.columns(2)
        bees = os.path.join(REV_DIR, "figures", "shap_lr_beeswarm.png")
        oofp = os.path.join(REV_DIR, "figures", "oof_susceptibility_lr.png")
        if os.path.exists(bees):
            col1.image(bees, caption="SHAP for the Logistic Regression model")
        if os.path.exists(oofp):
            col2.image(oofp, caption="Out-of-fold susceptibility map (Logistic Regression)")
        
        
        
# ── TAB 4: DISASTER INTELLIGENCE ─────────────────────────────────────────────
with tab4:
    st.markdown("### Population and Infrastructure Exposure")

    pop_fig = go.Figure(data=[go.Bar(
        x=pop_df['tier'], y=pop_df['population'],
        marker_color=['#39ff9d','#ffb454','#ff8c42','#ff5c5c','#6b7785'],
        text=[f"{v:,.0f}" for v in pop_df['population']], textposition='outside'
    )])
    pop_fig.update_layout(template="plotly_dark", height=340,
                          paper_bgcolor='#10161f', plot_bgcolor='#10161f',
                          title="Population by class, Logistic Regression out-of-fold map (WorldPop 2020, summed)",
                          margin=dict(l=10,r=10,t=40,b=10))
    st.plotly_chart(pop_fig, use_container_width=True)

    st.markdown(f"**{at_risk_pop:,.0f} people ({at_risk_pop/mapped_pop*100:.1f}% of the {mapped_pop:,.0f} on scored cells; "
                f"{at_risk_pop/total_pop*100:.1f}% of {total_pop:,.0f} in the LGA)** live on High or Very High cells. "
                f"These classes are the top half of a relative ranking, not a forecast.")

    st.markdown("---")
    order = ['Low', 'Moderate', 'High', 'Very High', 'Not scored']
    bar_cols = ['#39ff9d', '#ffb454', '#ff8c42', '#ff5c5c', '#6b7785']
    for col, (title, df) in zip(st.columns(3), [("Schools", schools_df),
                                                 ("Health facilities", health_df),
                                                 ("Major road ways", roads_df)]):
        vc = df['risk_label'].value_counts().reindex(order, fill_value=0)
        f = go.Figure(go.Bar(x=order, y=vc.values, marker_color=bar_cols,
                             text=vc.values, textposition='outside'))
        f.update_layout(template="plotly_dark", height=300, paper_bgcolor='#10161f',
                        plot_bgcolor='#10161f', margin=dict(l=10, r=10, t=40, b=10),
                        title=f"{title} by class (n = {len(df)})",
                        yaxis_range=[0, vc.max() * 1.2])
        col.plotly_chart(f, use_container_width=True)
    st.caption("Facilities and major-road ways from OpenStreetMap (NB09 export), each placed in "
               "the class of the cell it falls in; a road way is placed by its centre point.")

