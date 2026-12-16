/* GeoAID Flood Watch. One map: tap a spot to see its class, why, and the rain
   expected there. Static data in data/ comes from pipeline/build_static.py;
   data/live.json (pipeline/update_live.py, every 30 min) is the fallback
   forecast and adds the airport report and NASA IMERG. */
'use strict';

const SATELLITE = {
  version: 8,
  sources: {
    img: { type: 'raster', tileSize: 256, maxzoom: 19, attribution: 'Imagery © Esri, Maxar, Earthstar Geographics',
      tiles: ['https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'] },
    ref: { type: 'raster', tileSize: 256, maxzoom: 19,
      tiles: ['https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}'] },
  },
  layers: [{ id: 'img', type: 'raster', source: 'img' }, { id: 'ref', type: 'raster', source: 'ref' }],
};
const STYLE = {
  light: 'https://tiles.openfreemap.org/styles/positron',
  dark: 'https://tiles.openfreemap.org/styles/dark',
};
const WATCH_MM = 30, WARN_MM = 50;
const CENTRE = [3.272, 6.462];
const TIER = { 1: 'Low', 2: 'Moderate', 3: 'High', 4: 'Very High' };
const TIER_COL = { 1: '#fef0d9', 2: '#fdcc8a', 3: '#fc8d59', 4: '#d7301f' };
const MEANING = {
  4: 'Among the most flood-prone quarter of the mapped land in Amuwo Odofin.',
  3: 'More flood-prone than most of the LGA: the second-highest quarter.',
  2: 'Less flood-prone than most of the LGA: the second-lowest quarter.',
  1: 'Among the least flood-prone quarter of the mapped land in Amuwo Odofin.',
};
const FEATURE = {
  elevation: 'Height of the land', slope: 'Steepness of the ground', aspect: 'Direction the slope faces',
  flow_accumulation: 'Water draining in from around it', twi: 'Terrain wetness index', curvature: 'Shape of the ground',
  mean_annual_rainfall: 'Yearly rainfall', mean_rainy_days: 'Rainy days a year', extreme_rain_freq: 'How often very heavy rain falls',
  lulc: 'Land cover type', ndvi: 'Vegetation cover (greenery)', soil_permeability: 'How well the soil drains',
  distance_to_drainage: 'Distance to open water', gpm_antecedent_rainfall: 'Rain in the days before past storms',
};
const NO_DIRECTION = new Set(['aspect', 'lulc']);   // codes or angles: "higher than average" means nothing
const LEVELS = {
  normal: { text: 'No heavy rain expected', short: 'Normal', cls: 'st-normal',
    icon: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><circle cx="12" cy="12" r="9"/><path d="M8 12.5l2.7 2.7L16 9.8"/></svg>' },
  watch: { text: 'Heavy rain possible', short: 'Watch', cls: 'st-watch',
    icon: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><circle cx="12" cy="12" r="9"/><path d="M12 7v6M12 16.5v.5"/></svg>' },
  warning: { text: 'Very heavy rain expected', short: 'Warning', cls: 'st-warning',
    icon: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M12 3.5L2.5 20h19z"/><path d="M12 10v4.5M12 17.2v.4"/></svg>' },
  unknown: { text: 'Rain forecast unavailable', short: 'No data', cls: 'st-unknown',
    icon: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.2 2.4c-.5.2-.7.6-.7 1.1v.5M12 16.5v.5"/></svg>' },
};

const S = { base: 'map', meta: null, grid: null, events: null, fac: null, places: [], live: null, rainCache: {}, marker: null, map: null };
const $ = (q) => document.querySelector(q);
const fmt = (n) => Number(n).toLocaleString('en-GB');
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const getJSON = async (url) => { const r = await fetch(url, { cache: 'no-cache' }); if (!r.ok) throw new Error(url + ' ' + r.status); return r.json(); };
const theme = () => document.documentElement.dataset.theme;

/* ── rain ─────────────────────────────────────────────────────────────── */
async function forecastAt(lon, lat) {
  const key = lon.toFixed(2) + ',' + lat.toFixed(2);
  if (S.rainCache[key]) return S.rainCache[key];
  let f = null;
  try {
    const js = await getJSON(`https://api.open-meteo.com/v1/forecast?latitude=${lat.toFixed(4)}&longitude=${lon.toFixed(4)}` +
      '&hourly=precipitation,precipitation_probability&past_days=1&forecast_days=3&timezone=Africa%2FLagos');
    f = { time: js.hourly.time, mm: js.hourly.precipitation, prob: js.hourly.precipitation_probability, cached: false };
  } catch (e) {
    if (S.live && S.live.forecast) f = { ...S.live.forecast, cached: true };   // LGA-centre copy saved by the scheduled job
  }
  return (S.rainCache[key] = f);
}
function summarise(f) {
  if (!f) return null;
  const now = new Date(Date.now() + 3600e3).toISOString().slice(0, 13);          // Lagos is UTC+1 all year
  const i0 = f.time.findIndex((t) => t.slice(0, 13) === now);
  if (i0 < 0) return null;
  const v = (i) => (f.mm[i] == null ? 0 : f.mm[i]);
  const sum = (a, b) => { let s = 0; for (let i = Math.max(0, a); i < Math.min(f.mm.length, b); i++) s += v(i); return s; };
  let max24 = 0, at = i0;
  for (let s = i0; s <= i0 + 24; s++) { const t = sum(s, s + 24); if (t > max24) { max24 = t; at = s; } }
  let peak = i0; for (let i = at; i < Math.min(f.mm.length, at + 24); i++) if (v(i) > v(peak)) peak = i;
  return { level: max24 >= WARN_MM ? 'warning' : max24 >= WATCH_MM ? 'watch' : 'normal',
           next24: sum(i0, i0 + 24), next48: sum(i0, i0 + 48), max24, peak: f.time[peak], cached: f.cached };
}
const whenText = (t) => new Date(t + ':00Z').toLocaleString('en-GB', { weekday: 'long', hour: 'numeric', timeZone: 'UTC' });
async function renderStatus() {
  const s = summarise(await forecastAt(...CENTRE)), L = LEVELS[s ? s.level : 'unknown'], el = $('#status');
  el.className = 'status-pill ' + L.cls;
  el.innerHTML = L.icon + (s ? (s.level === 'normal' ? `${L.text} in the next 48 h` : `${L.short}: about ${s.max24.toFixed(0)} mm in 24 h, heaviest ${whenText(s.peak)}`) : L.text);
  el.title = 'Prototype alert, not a flood forecast. Open-Meteo forecast for the centre of the LGA.';
}

/* ── map ──────────────────────────────────────────────────────────────── */
function styleFor() { return S.base === 'satellite' ? SATELLITE : STYLE[theme()]; }
function addLayers() {
  const m = S.map;
  m.addSource('risk', { type: 'image', url: 'data/risk_tiers.png', coordinates: S.meta.image_coords });
  m.addLayer({ id: 'risk', type: 'raster', source: 'risk', paint: { 'raster-opacity': S.base === 'satellite' ? 0.7 : 0.8, 'raster-resampling': 'nearest', 'raster-fade-duration': 0 } });
  const ev = $('#lyr-event').value || 1;
  m.addSource('event', { type: 'image', url: `data/event_${ev}.png`, coordinates: S.events.bounds });
  m.addLayer({ id: 'event', type: 'raster', source: 'event', paint: { 'raster-opacity': 0.95, 'raster-resampling': 'nearest', 'raster-fade-duration': 0 } });
  m.addSource('lga', { type: 'geojson', data: 'data/lga.geojson' });
  m.addLayer({ id: 'lga', type: 'line', source: 'lga', paint: { 'line-color': S.base === 'satellite' || theme() === 'dark' ? '#ffffff' : '#0f1b2d', 'line-width': 1.8 } });
  m.addSource('fac', { type: 'geojson', data: S.fac });
  for (const [kind, col] of [['schools', '#6d4ce0'], ['health', '#0f8a7e']]) {
    m.addLayer({ id: 'fac-' + kind, type: 'circle', source: 'fac', filter: ['==', ['get', 'kind'], kind],
      paint: { 'circle-radius': ['interpolate', ['linear'], ['zoom'], 11, 3.5, 15, 7], 'circle-color': col, 'circle-stroke-color': '#fff', 'circle-stroke-width': 1.5 } });
  }
  applyLayers();
}
function applyLayers() {
  const m = S.map; if (!m.getLayer('risk')) return;
  const vis = (id, on) => m.setLayoutProperty(id, 'visibility', on ? 'visible' : 'none');
  vis('risk', $('#lyr-risk').checked);
  vis('fac-schools', $('#lyr-schools').checked);
  vis('fac-health', $('#lyr-health').checked);
  const ev = $('#lyr-event').value;
  vis('event', !!ev); $('#legend-event').hidden = !ev;
  const e = ev && S.events.events.find((x) => x.id === +ev);
  $('#event-note').textContent = e ? `${Math.round(e.share_in_high * 100)}% of the radar flood pixels from ${e.label} fall on High or Very High cells. These floods trained the model, so this is not an independent test.` : '';
}
function cellAt(lng, lat) {
  const g = S.grid, c = Math.floor((lng - g.west) / g.dx), r = Math.floor((lat - g.north) / g.dy);
  if (c < 0 || r < 0 || c >= g.w || r >= g.h) return null;
  const i = r * g.w + c;
  return { tier: g.tier[i], score: g.prob[i], rf: g.rf[i], pop: g.pop[i], area: g.area[i], why: g.why.slice(i * 3, i * 3 + 3) };
}

/* ── the details card ─────────────────────────────────────────────────── */
function whyList(why) {
  return why.filter((w) => w !== 0).map((w) => {
    const j = Math.abs(w) - 1, name = S.meta.features[j], above = w > 0;
    const raises = Math.sign(S.meta.coef[j]) * (above ? 1 : -1) > 0;
    const txt = NO_DIRECTION.has(name) ? `${FEATURE[name]} at this spot` : `${FEATURE[name]}: ${above ? 'higher' : 'lower'} than average`;
    return `<li><span class="arr ${raises ? 'up' : 'down'}">${raises ? '↑' : '↓'}</span><span>${txt}, which ${raises ? 'raises' : 'lowers'} the rating</span></li>`;
  }).join('');
}
function advice(tier, lvl) {
  const out = [];
  if (lvl === 'warning') out.push('Very heavy rain is expected. Do not walk or drive through flood water: shallow moving water can knock a person over or carry a car.');
  if (lvl === 'watch') out.push('Heavy rain is possible. Move valuables and documents off the floor and avoid parking in low spots.');
  if (tier >= 3) out.push('Keep the drains near you clear, keep valuables raised, and know a way out that avoids low roads.');
  else out.push('Flooding is less likely here than in most of the LGA, but very heavy rain can still flood it. Keep nearby drains clear.');
  out.push('In an emergency in Lagos, call 112 or 767.');
  return out.map((t) => `<li>${esc(t)}</li>`).join('');
}
async function showSpot(lngLat, facility) {
  const { lng, lat } = lngLat, cell = cellAt(lng, lat);
  if (!S.marker) S.marker = new maplibregl.Marker({ color: '#185fd2' });
  S.marker.setLngLat(lngLat).addTo(S.map);
  const near = cell && cell.area >= 0 ? `Near ${esc(S.places[cell.area])} · ` : '';
  const where = `${near}${lat.toFixed(5)}, ${lng.toFixed(5)}`;
  const fac = facility ? `<div class="c-sub">${facility.kind === 'schools' ? 'School' : 'Health facility'}: <b>${esc(facility.name)}</b></div>` : '';
  const close = '<button class="c-close" aria-label="Close" onclick="clearSpot()">×</button>';
  let html;
  if (!cell || cell.area < 0) {
    html = `<div class="c-head"><div><h2 class="c-title">Outside the study area</h2><div class="c-sub">${where}</div></div>${close}</div>
      <p class="c-meaning">This map covers Amuwo Odofin LGA only.</p>`;
  } else if (cell.tier < 1) {
    html = `<div class="c-head"><span class="c-swatch" style="background:#c7ccd3"></span><div><h2 class="c-title">Not scored</h2><div class="c-sub">${where}</div>${fac}</div>${close}</div>
      <p class="c-meaning">This spot is open water, wetland, mangrove or has missing data, so the model did not rate it.</p>`;
  } else {
    html = `<div class="c-head"><span class="c-swatch" style="background:${TIER_COL[cell.tier]}"></span>
        <div><h2 class="c-title">${TIER[cell.tier]} flood susceptibility</h2><div class="c-sub">${where}</div>${fac}</div>${close}</div>
      <p class="c-meaning">${MEANING[cell.tier]}</p>
      <div class="c-h">Why</div><ul class="why">${whyList(cell.why)}</ul>
      <div class="c-h">Rain here</div><div id="spot-rain">Loading forecast…</div>
      <div class="c-h">What you can do</div><ul class="advice" id="spot-advice">${advice(cell.tier, 'normal')}</ul>
      <div class="c-h">Details</div>
      <div class="facts">
        <span>People in this 100 m cell (WorldPop 2020)</span><span>≈ ${fmt(cell.pop)}</span>
        <span>Model score (relative, 0 to 1)</span><span>${(cell.score / 100).toFixed(2)}</span>
        <span>Random Forest gives this spot</span><span>${TIER[cell.rf] || 'Not scored'}</span>
      </div>`;
  }
  $('#card-body').innerHTML = html;
  $('#card').scrollTop = 0;
  if (!cell || cell.tier < 1) return;
  const s = summarise(await forecastAt(lng, lat)), lvl = s ? s.level : 'unknown', L = LEVELS[lvl];
  const box = $('#spot-rain'); if (!box) return;
  box.innerHTML = s ? `<div class="rain"><div class="rain-num"><div><b>${s.next24.toFixed(1)} mm</b>next 24 h</div><div><b>${s.next48.toFixed(1)} mm</b>next 48 h</div></div>
      <span class="chip ${L.cls}">${L.icon}${L.short}</span></div>
      <p class="rain-note">${s.level === 'normal' ? 'No heavy rain in the forecast.' : `${L.text}, heaviest ${whenText(s.peak)}.`} Prototype alert, not a flood forecast.${s.cached ? ' Saved forecast for the LGA centre.' : ''}</p>`
    : `<p class="rain-note">${L.text}. Try again in a few minutes.</p>`;
  $('#spot-advice').innerHTML = advice(cell.tier, lvl);
}
window.clearSpot = () => {
  if (S.marker) S.marker.remove();
  $('#card-body').innerHTML = `<div class="card-hint"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 21s-7-6.2-7-11.5a7 7 0 0 1 14 0C19 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/></svg>
    <div><b>Tap any spot on the map</b><br>to see its flood rating, why it has that rating, and the rain expected there.</div></div>`;
};

/* ── wiring ───────────────────────────────────────────────────────────── */
function setStyle() { S.map.setStyle(styleFor(), { diff: false }); }
function wire() {
  document.querySelectorAll('.seg button').forEach((b) => b.addEventListener('click', () => {
    S.base = b.dataset.base;
    document.querySelectorAll('.seg button').forEach((x) => x.classList.toggle('on', x === b));
    setStyle();
  }));
  $('#theme').addEventListener('click', () => {
    const t = theme() === 'dark' ? 'light' : 'dark';
    document.documentElement.dataset.theme = t; localStorage.setItem('theme', t);
    setStyle();
  });
  $('#layers-btn').addEventListener('click', () => {
    const p = $('#layers'); p.hidden = !p.hidden; $('#layers-btn').setAttribute('aria-expanded', !p.hidden);
  });
  $('#lyr-event').innerHTML += S.events.events.map((e) => `<option value="${e.id}">${esc(e.label)}</option>`).join('');
  ['#lyr-risk', '#lyr-schools', '#lyr-health'].forEach((q) => $(q).addEventListener('change', applyLayers));
  $('#lyr-event').addEventListener('change', () => {
    const ev = $('#lyr-event').value;
    if (ev) S.map.getSource('event').updateImage({ url: `data/event_${ev}.png`, coordinates: S.events.bounds });
    applyLayers();
  });
  $('#about-btn').addEventListener('click', () => $('#about').showModal());
  $('#copy-cite').addEventListener('click', async () => {
    try { await navigator.clipboard.writeText($('#cite-text').textContent); $('#copy-cite').textContent = 'Copied'; }
    catch { $('#copy-cite').textContent = 'Select the text above to copy it'; }
  });
  const pb = S.meta.pop_by_class;
  $('#about-pop').textContent = fmt(pb.High + pb['Very High']) + ' of ' + fmt(S.meta.total_pop);
  $('#about-sch').textContent = S.meta.facilities_high.schools;
  $('#about-hf').textContent = S.meta.facilities_high.health;
  if (S.live) {
    if (!S.live.imerg) $('#about-imerg').innerHTML += ' <i>Not connected yet: it needs a NASA Earthdata token.</i>';
    else $('#about-imerg').innerHTML += ` Last 24 h over the LGA: ${S.live.imerg.total_24h} mm.`;
    if (S.live.airport) {
      const t = new Date(S.live.airport.time_utc).toLocaleString('en-GB', { timeZone: 'Africa/Lagos', hour: '2-digit', minute: '2-digit', weekday: 'short' });
      $('#about-metar').innerHTML += ` Latest (${t} WAT): ${S.live.airport.raining ? 'rain reported' : 'no rain reported'}.`;
    }
  }
}
async function main() {
  [S.meta, S.grid, S.events, S.fac] = await Promise.all(['data/meta.json', 'data/grid.json', 'data/events.json', 'data/facilities.geojson'].map(getJSON));
  S.places = (await getJSON('data/areas.geojson')).features.map((f) => f.properties.name);
  try { S.live = await getJSON('data/live.json'); } catch { S.live = null; }
  S.map = new maplibregl.Map({ container: 'map', style: styleFor(), center: CENTRE, zoom: 11.7, attributionControl: { compact: true } });
  S.map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'bottom-right');
  S.map.addControl(new maplibregl.GeolocateControl({ positionOptions: { enableHighAccuracy: true } }), 'bottom-right');
  S.map.addControl(new maplibregl.ScaleControl({ unit: 'metric' }), 'bottom-right');
  S.map.on('style.load', addLayers);
  S.map.on('click', (e) => {
    const layers = ['fac-schools', 'fac-health'].filter((l) => S.map.getLayer(l) && S.map.getLayoutProperty(l, 'visibility') === 'visible');
    const f = layers.length ? S.map.queryRenderedFeatures(e.point, { layers }) : [];
    showSpot(f.length ? { lng: f[0].geometry.coordinates[0], lat: f[0].geometry.coordinates[1] } : e.lngLat, f.length ? f[0].properties : null);
  });
  for (const l of ['fac-schools', 'fac-health']) {
    S.map.on('mouseenter', l, () => { S.map.getCanvas().style.cursor = 'pointer'; });
    S.map.on('mouseleave', l, () => { S.map.getCanvas().style.cursor = ''; });
  }
  wire();
  renderStatus();
  setInterval(() => { S.rainCache = {}; renderStatus(); }, 30 * 60 * 1000);
}
main().catch((e) => { console.error(e); $('#status').textContent = 'The map data could not be loaded.'; });
