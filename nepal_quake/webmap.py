"""Tiny HTTP server: interactive Leaflet map + JSON API backed by the SQLite DB."""
import json
import math
import threading
from pathlib import Path
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .assess import AssessConfig, assess_quake
from .db import Quake
from .lakes import load_lakes
from urllib.parse import urlparse, parse_qs

ABOUT = r"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>About - Nepal Earthquake &amp; Glacial Lake Monitor</title>
<style>body{font-family:system-ui,sans-serif;max-width:760px;margin:30px auto;padding:0 16px;line-height:1.5;color:#222}
h1{font-size:24px}h2{font-size:17px;margin-top:26px}code{background:#f0f0f0;padding:1px 5px;border-radius:3px}
.warn{background:#fff5f5;border-left:4px solid #b00020;padding:8px 12px}a{color:#0b5cad}</style></head><body>
<p><a href="/">&larr; back to the map</a></p>
<h1>Nepal Earthquake &amp; Glacial Lake Monitor</h1>
<p>Tracks earthquakes in and around Nepal and screens the 47 potentially dangerous glacial lakes listed by ICIMOD/UNDP (2020):
for each quake it estimates the ground shaking at every lake and compares it with a reference level.</p>
<div class="warn"><b>This is a screening level, not a probability of outburst and not an official warning.</b>
Follow DHM Nepal, ICIMOD and the National Seismological Centre for real alerts.</div>
<h2>How an alert is made</h2>
<ol><li>Distance from the quake to each lake (epicentral distance, then hypocentral using the depth).</li>
<li>Median rock-site shaking (PGA) from the Atkinson &amp; Boore (2003) subduction-interface equation; one standard deviation is added so alerts lean cautious.</li>
<li>That value is divided by the reference level (0.25 g, a laboratory-experiment threshold chosen for this project; a 2026 moraine study puts idealised-slope failure nearer 0.5 g).</li>
<li>Level: NOTICE once a lake passes its rank floor (Rank I 10%, II 20%, III 30%), APPROACHING at 50%, AT THRESHOLD at 100%; any lake within 200 km of an M7+ quake gets at least REVIEW.</li></ol>
<h2>Limits</h2>
<ul><li>The equation is generic (not Nepal-specific) and least certain close to the source.</li>
<li>Rock-site estimate only: no moraine amplification, landslides or ice avalanches; large-quake rupture length is not modelled.</li>
<li>The 2015 Gorkha and Dolakha quakes caused no clear outburst floods, so the backtest shows the tool does not cry wolf, not that it can detect danger.</li>
<li>The alert floors and cut-offs are this program's own choices, not from a published source.</li></ul>
<h2>Data</h2>
<p>Lakes and hazard ranks: ICIMOD/UNDP (2020). Earthquakes: FDSN catalogs (EarthScope, USGS). Map: Leaflet, OpenStreetMap, OpenTopoMap.</p>
<h2>JSON API</h2>
<ul><li><code>/api/quakes?days=30&amp;min_mag=0</code></li><li><code>/api/lakes?days=30</code></li>
<li><code>/api/assess?lat=28.231&amp;lon=84.731&amp;mag=7.8&amp;depth=8.2</code> (what-if)</li><li><code>/health</code></li></ul>
</body></html>"""

PAGE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Nepal Earthquake &amp; Glacial Lake Monitor</title>
<link rel="stylesheet" href="/static/leaflet.css">
<style>
 html,body{height:100%;margin:0;font-family:system-ui,sans-serif}
 #wrap{display:flex;height:100%}
 #side{width:340px;display:flex;flex-direction:column;border-right:1px solid #ccc;background:#fafafa}
 #head{padding:10px 12px;border-bottom:1px solid #ddd}
 #head h1{font-size:16px;margin:0 0 6px}
 .row{display:flex;gap:8px;align-items:center;margin:4px 0;font-size:13px}
 .row input[type=range]{flex:1}
 #list{overflow:auto;flex:1}
 .item{padding:8px 12px;border-bottom:1px solid #eee;cursor:pointer;display:flex;gap:10px}
 .item:hover{background:#eef4ff}
 .mag{min-width:42px;height:42px;border-radius:50%;color:#fff;font-weight:700;display:flex;align-items:center;justify-content:center;font-size:14px}
 .meta{font-size:12px;color:#555}.place{font-size:13px;font-weight:600}
 #map{flex:1}
 #toast{position:fixed;top:14px;left:50%;transform:translateX(-50%);background:#b00020;color:#fff;
   padding:12px 20px;border-radius:8px;font-weight:600;z-index:9999;display:none;box-shadow:0 4px 16px #0006;cursor:pointer}
 #status{font-size:11px;color:#777;margin-top:4px}
 #lakebox{max-height:32%;overflow:auto;border-bottom:2px solid #b00020;background:#fff5f5}
 #lakebox h2{font-size:13px;margin:0;padding:6px 12px;background:#b00020;color:#fff;position:sticky;top:0}
 .la{padding:7px 12px;border-bottom:1px solid #f0caca;cursor:pointer;font-size:12px}
 .la:hover{background:#ffe3e3}.la b{font-size:13px}
 .lv{display:inline-block;padding:1px 6px;border-radius:4px;color:#fff;font-size:11px;font-weight:700;margin-right:4px}
 .lk{width:0;height:0;border-left:9px solid transparent;border-right:9px solid transparent;border-bottom:16px solid #888;filter:drop-shadow(0 0 1px #000)}
 .lk.pulse{animation:pulse 1s infinite}
 @keyframes pulse{0%{transform:scale(1)}50%{transform:scale(1.7)}100%{transform:scale(1)}}
 #toast2{position:fixed;top:64px;left:50%;transform:translateX(-50%);background:#4a0010;color:#fff;border:3px solid #ff5252;
   padding:12px 20px;border-radius:8px;font-weight:600;z-index:9999;display:none;max-width:560px;cursor:pointer;box-shadow:0 4px 16px #0008}
 #wi{padding:8px 12px;border-bottom:1px solid #ddd;background:#f3f7ff;font-size:12px}
 #wi h2{font-size:13px;margin:0 0 4px}
 #wi input{width:62px}
 #wi button{margin:2px 2px 0 0;cursor:pointer}
 #wires{margin-top:4px;max-height:140px;overflow:auto}
 #demo{position:fixed;bottom:0;left:340px;right:0;background:#4a0010;color:#fff;text-align:center;font-size:12px;padding:4px;z-index:9998}
 @media(max-width:700px){#wrap{flex-direction:column-reverse}#side{width:auto;height:40%}}
</style></head><body>
<div id="toast"></div><div id="toast2"></div>
<!--DEMO_BANNER-->
<div id="wrap">
 <div id="side">
  <div id="head">
   <h1>Nepal &amp; surroundings &mdash; earthquakes <a href="/about" style="font-size:12px;font-weight:400">About &amp; limits</a></h1>
   <div class="row">Min magnitude <input id="mm" type="range" min="0" max="7" step="0.5" value="0"><b id="mmv">0</b></div>
   <div class="row">Period
     <select id="days"><option value="1">24 hours</option><option value="7">7 days</option>
     <option value="30" selected>30 days</option><option value="365">1 year</option><option value="36500">All time</option></select>
     <label><input type="checkbox" id="sound" checked> sound</label></div>
   <div id="status">loading…</div>
  </div>
  <div id="lakebox"><h2>&#9888; Glacial-lake alerts (screening, not probability)</h2><div id="lakealerts"><div class="la">none in this period</div></div></div>
  <div id="wi"><h2>What-if quake</h2>
   <div>lat <input id="wlat" value="28.231"> lon <input id="wlon" value="84.731"></div>
   <div>Mw <input id="wmag" value="7.8"> depth km <input id="wdep" value="8"></div>
   <button id="wgo">Simulate</button><button id="wgorkha">Gorkha 2015</button><button id="wdolakha">Dolakha 2015</button>
   <button id="wclear">Clear</button><div><small>Tip: click the map to set the epicentre.</small></div>
   <div id="wires"></div></div>
  <div id="list"></div>
 </div>
 <div id="map"></div>
</div>
<script src="/static/leaflet.js"></script>
<script>
const NPT_MS = (5*60+45)*60000;
const map = L.map('map').setView([28.3, 84.1], 6);
const DEMO = /*DEMO_FLAG*/false;
const osm = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:18,attribution:'&copy; OpenStreetMap'});
// Offline basemap: bundled PNG (Natural Earth, Web Mercator) pinned to its exact lat/lon bounds, no internet needed.
const offline = L.imageOverlay('/static/nepal_offline.png',[[22,76],[34,92]],{pane:'tilePane',
  attribution:'Offline map: Natural Earth (public domain)'});
(DEMO ? offline : osm).addTo(map);
let tileOK = 0, tileBad = 0;
osm.on('tileload',()=>tileOK++);
osm.on('tileerror',()=>{ if(++tileBad>=6 && !tileOK && map.hasLayer(osm)){   // no internet: fall back automatically
  map.removeLayer(osm); offline.addTo(map);
  document.getElementById('status').insertAdjacentHTML('beforeend',' &middot; map tiles unreachable, using bundled offline map'); }});
const topo = L.tileLayer('https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png',{maxZoom:17,attribution:'&copy; OpenTopoMap'});
L.control.layers({'Street':osm,'Terrain':topo,'Offline (bundled)':offline}).addTo(map);
// Nepal outline box of the monitored region
L.rectangle([[25,79],[31.5,89]],{color:'#888',weight:1,fill:false,dashArray:'4'}).addTo(map);
const layer = L.layerGroup().addTo(map);
const markers = {};
let known = null, knownLA = null;
const lakeLayer = L.layerGroup().addTo(map), lineLayer = L.layerGroup().addTo(map);
const RC = {I:'#7a0019', II:'#e6550d', III:'#c9a400'}, LC = {1:'#c9a400',2:'#8856a7',3:'#e6550d',4:'#b00020'};
const LN = {1:'NOTICE',2:'REVIEW',3:'APPROACHING',4:'AT THRESHOLD'};
const lakeMarkers = {};
map.createPane('lakes'); map.getPane('lakes').style.zIndex = 650;

const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const color = m => m>=6?'#7a0019':m>=5?'#d7191c':m>=4?'#fd8d3c':m>=3?'#fecc5c':'#a1d99b';
const radius = m => Math.max(5, 4 + (m||0)*3.2);
function npt(t){const d=new Date(new Date(t).getTime()+NPT_MS);return d.toISOString().replace('T',' ').slice(0,19)+' NPT';}
function ago(t){const s=(Date.now()-new Date(t))/1000;if(s<3600)return Math.round(s/60)+' min ago';
  if(s<86400)return (s/3600).toFixed(1)+' h ago';return (s/86400).toFixed(1)+' days ago';}
function beep(){try{const c=new (window.AudioContext||window.webkitAudioContext)(),o=c.createOscillator();
  o.frequency.value=880;o.connect(c.destination);o.start();setTimeout(()=>o.stop(),350);}catch(e){}}
function toast(q){const t=document.getElementById('toast');
  t.textContent='New earthquake M'+(q.mag??'?')+' — '+q.place;t.style.display='block';
  t.onclick=()=>{t.style.display='none';focus(q.event_id)};setTimeout(()=>t.style.display='none',15000);
  if(document.getElementById('sound').checked)beep();}
function focus(id){const m=markers[id];if(!m)return;map.flyTo(m.getLatLng(),Math.max(map.getZoom(),8));m.openPopup();}

async function load(){
  const mm=document.getElementById('mm').value, days=document.getElementById('days').value;
  let data;
  try{ data=await (await fetch(`/api/quakes?min_mag=${mm}&days=${days}`)).json(); }
  catch(e){document.getElementById('status').textContent='server unreachable';return;}
  layer.clearLayers(); for(const k in markers) delete markers[k];
  const list=document.getElementById('list'); list.innerHTML='';
  data.quakes.forEach(q=>{
    const m=L.circleMarker([q.lat,q.lon],{radius:radius(q.mag),color:'#222',weight:1,
      fillColor:color(q.mag||0),fillOpacity:.8}).addTo(layer);
    m.bindPopup(`<b>M${q.mag??'?'} ${esc(q.mag_type)}</b><br>${esc(q.place)}<br>${npt(q.time_utc)} (${ago(q.time_utc)})<br>
      Depth: ${q.depth_km??'?'} km<br>Lat/Lon: ${q.lat.toFixed(3)}, ${q.lon.toFixed(3)}<br><small>${esc(q.source)}</small>`);
    m.bindTooltip(`M${q.mag??'?'} · ${esc(q.place)}`);
    markers[q.event_id]=m;
    const d=document.createElement('div');d.className='item';
    d.innerHTML=`<div class="mag" style="background:${color(q.mag||0)};color:${(q.mag||0)<4?'#222':'#fff'}">${q.mag!=null?q.mag.toFixed(1):'?'}</div>
      <div><div class="place">${esc(q.place)}</div><div class="meta">${npt(q.time_utc)} · ${ago(q.time_utc)}<br>depth ${q.depth_km??'?'} km</div></div>`;
    d.onclick=()=>focus(q.event_id); list.appendChild(d);
  });
  // alert for events that appeared since last refresh
  if(known!==null) data.quakes.filter(q=>!known.has(q.event_id)&&(q.mag||0)>=data.alert_min_mag&&
      (Date.now()-new Date(q.time_utc))<86400000).forEach(toast);
  known=new Set(data.quakes.map(q=>q.event_id));
  document.getElementById('status').textContent=
    `${data.quakes.length} events · updated ${new Date().toLocaleTimeString()} · auto-refresh 20s`;
}
async function loadLakes(){
  const days=document.getElementById('days').value;
  let d; try{ d=await (await fetch(`/api/lakes?days=${days}`)).json(); }catch(e){return;}
  lakeLayer.clearLayers(); lineLayer.clearLayers(); for(const k in lakeMarkers) delete lakeMarkers[k];
  d.lakes.forEach(l=>{
    const a=l.alerts[0], recent=a&&(Date.now()-new Date(a.time_utc))<86400000;
    const icon=L.divIcon({className:'',iconSize:[18,16],iconAnchor:[9,14],
      html:`<div class="lk ${recent?'pulse':''}" style="border-bottom-color:${RC[l.rank]}"></div>`});
    const m=L.marker([l.lat,l.lon],{icon,pane:'lakes'}).addTo(lakeLayer);
    m.bindTooltip(`Rank ${l.rank} lake: ${esc(l.name)}`);
    m.bindPopup(`<b>${esc(l.name)}</b><br>Hazard rank <b>${l.rank}</b> (I = highest) &middot; ${esc(l.country)}<br>${esc(l.basin)} / ${esc(l.sub_basin)}<br>
      <small>${esc(l.description)}</small>`+(l.elevation_m||l.area_km2||l.volume_mm3?`<br><small><b>Measured:</b> ${[l.elevation_m?l.elevation_m.toFixed(0)+' m a.s.l.':'',l.area_km2?l.area_km2.toFixed(2)+' km²':'',l.volume_mm3?l.volume_mm3.toFixed(1)+' million m³ ('+l.volume_year+')':''].filter(Boolean).join(' · ')}</small>`:'')+(l.water_lowered?`<br><small>Water lowered: ${esc(l.water_lowered.replace('Yes: ',''))}</small>`:'')+(l.features?`<br><small>Report notes: ${esc(l.features)}</small>`:'')+(a?`<hr><b style="color:${LC[a.level]}">${LN[a.level]}</b>: M${a.mag.toFixed(1)} ${esc(a.place)}<br>
      ${a.dist_km.toFixed(0)} km away; est. PGA ${a.pga_hi_g.toFixed(3)} g (+1&sigma;) = ${(a.fraction*100).toFixed(0)}% of 0.25 g<br>${npt(a.time_utc)}`:
      `<hr><small>No alert in this period</small>`));
    lakeMarkers[l.lake_id]=m;
  });
  const box=document.getElementById('lakealerts'); box.innerHTML='';
  if(!d.alerts.length) box.innerHTML='<div class="la">none in this period</div>';
  d.alerts.forEach(a=>{
    const el=document.createElement('div'); el.className='la';
    el.innerHTML=`<span class="lv" style="background:${LC[a.level]}">${LN[a.level]}</span><b>${esc(a.lake_name)}</b> (Rank ${a.rank}, ${a.country})<br>
      M${a.mag.toFixed(1)} ${esc(a.place)} &middot; ${a.dist_km.toFixed(0)} km &middot; ${(a.fraction*100).toFixed(0)}% of 0.25 g<br>
      <span style="color:#777">${npt(a.time_utc)} &middot; ${ago(a.time_utc)}</span>`;
    el.onclick=()=>{lineLayer.clearLayers();
      L.polyline([[a.qlat,a.qlon],[a.lake_lat,a.lake_lon]],{color:LC[a.level],weight:3,dashArray:'6'}).addTo(lineLayer);
      map.fitBounds([[a.qlat,a.qlon],[a.lake_lat,a.lake_lon]],{padding:[60,60]});
      const m=lakeMarkers[a.lake_id]; if(m) m.openPopup();};
    box.appendChild(el);
  });
  if(knownLA!==null) d.alerts.filter(a=>!knownLA.has(a.event_id+a.lake_id+a.level)&&(Date.now()-new Date(a.time_utc))<86400000)
    .forEach(a=>{const t=document.getElementById('toast2');
      t.innerHTML=`&#9888; LAKE ALERT (${LN[a.level]}): Rank ${a.rank} ${esc(a.lake_name)} &mdash; M${a.mag.toFixed(1)} ${esc(a.place)}, ${a.dist_km.toFixed(0)} km away.<br><small>Screening level only, not an outburst probability.</small>`;
      t.style.display='block'; t.onclick=()=>{t.style.display='none';el_focus(a)}; setTimeout(()=>t.style.display='none',30000);
      if(document.getElementById('sound').checked){beep();setTimeout(beep,450);}});
  knownLA=new Set(d.alerts.map(a=>a.event_id+a.lake_id+a.level));
}
function el_focus(a){const m=lakeMarkers[a.lake_id]; if(m){map.flyTo(m.getLatLng(),9); m.openPopup();}}
document.getElementById('mm').oninput=e=>{document.getElementById('mmv').textContent=e.target.value;known=null;load();};
document.getElementById('days').onchange=()=>{known=null;knownLA=null;load();loadLakes();};

// ---- what-if quake ----
const wiLayer=L.layerGroup().addTo(map);
async function whatif(){
  const g=id=>document.getElementById(id).value;
  const out=document.getElementById('wires'); wiLayer.clearLayers();
  let r; try{ r=await (await fetch(`/api/assess?lat=${encodeURIComponent(g('wlat'))}&lon=${encodeURIComponent(g('wlon'))}&mag=${encodeURIComponent(g('wmag'))}&depth=${encodeURIComponent(g('wdep'))}`)).json(); }
  catch(e){out.textContent='server unreachable';return;}
  if(r.error){out.textContent=r.error;return;}
  const la=+g('wlat'), lo=+g('wlon');
  L.circleMarker([la,lo],{radius:radius(+g('wmag')),color:'#000',weight:2,fillColor:'#fff',fillOpacity:.6}).bindTooltip('Scenario epicentre').addTo(wiLayer);
  const ref=r.reference_pga_g;
  out.innerHTML=`<b>${r.assessments.length}</b> lake(s) flagged (reference ${ref} g)`;
  r.assessments.forEach(a=>{
    const lk=a.lake;
    L.polyline([[la,lo],[lk.lat,lk.lon]],{color:LC[a.level]||'#888',weight:2,dashArray:'5'}).addTo(wiLayer);
    L.circleMarker([lk.lat,lk.lon],{radius:9,color:LC[a.level]||'#888',weight:3,fill:false}).addTo(wiLayer);
    const d=document.createElement('div'); d.className='la';
    d.innerHTML=`<span class="lv" style="background:${LC[a.level]}">${LN[a.level]}</span><b>${esc(lk.name)}</b> (Rank ${lk.rank}) ${a.dist_epi_km.toFixed(0)} km &middot; ${(a.fraction_of_failure_pga*100).toFixed(0)}%`;
    d.onclick=()=>map.flyTo([lk.lat,lk.lon],9); out.appendChild(d);
  });
  map.fitBounds([[la,lo]].concat(r.assessments.map(a=>[a.lake.lat,a.lake.lon])),{padding:[50,50],maxZoom:8});
}
function wset(la,lo,m,d){['wlat','wlon','wmag','wdep'].forEach((id,i)=>document.getElementById(id).value=[la,lo,m,d][i]);whatif();}
document.getElementById('wgo').onclick=whatif;
document.getElementById('wgorkha').onclick=()=>wset(28.231,84.731,7.8,8.2);
document.getElementById('wdolakha').onclick=()=>wset(27.809,86.066,7.3,15);
document.getElementById('wclear').onclick=()=>{wiLayer.clearLayers();document.getElementById('wires').innerHTML='';};
map.on('click',e=>{document.getElementById('wlat').value=e.latlng.lat.toFixed(3);document.getElementById('wlon').value=e.latlng.lng.toFixed(3);whatif();});
load(); loadLakes(); setInterval(load,20000); setInterval(loadLakes,20000);
</script></body></html>"""


def _json(code, obj):
    return code, json.dumps(obj).encode(), "application/json"


def _num(qs, key, default=None, lo=-math.inf, hi=math.inf):
    """Parse one finite float query parameter within [lo, hi]; raises ValueError otherwise."""
    raw = qs.get(key, [None])[0]
    if raw is None or raw == "":
        if default is None:
            raise ValueError(key)
        return default
    v = float(raw)
    if not math.isfinite(v) or not lo <= v <= hi:
        raise ValueError(key)
    return v


def _days(qs, default=30.0):
    """Lenient look-back window: junk text -> ValueError (400); nan -> default; inf/huge/negative -> clamped."""
    raw = qs.get("days", [None])[0]
    if raw is None or raw == "":
        return default
    v = float(raw)
    return default if math.isnan(v) else min(max(v, 0.0), 36500.0)


_STATIC = Path(__file__).parent / "static"
_STATIC_TYPES = {".js": "application/javascript", ".css": "text/css", ".png": "image/png",
                 ".txt": "text/plain"}


def _static(path):
    """Serve a bundled file from nepal_quake/static (Leaflet). Rejects any path outside that folder."""
    rel = path[len("/static/"):]
    f = (_STATIC / rel).resolve()
    if _STATIC.resolve() not in f.parents or not f.is_file() or f.suffix not in _STATIC_TYPES:
        return 404, b"not found", "text/plain"
    return 200, f.read_bytes(), _STATIC_TYPES[f.suffix]


def _page(cfg):
    if not getattr(cfg, "demo", False):
        return PAGE
    return (PAGE.replace('/*DEMO_FLAG*/false', 'true').replace('<!--DEMO_BANNER-->', '<div id="demo">DEMO MODE: replayed 2015 earthquakes, not live data. '
                         'Try the What-if panel, or click the map.</div>')
                .replace('<option value="30" selected>', '<option value="30">')
                .replace('<option value="36500">', '<option value="36500" selected>'))


def make_router(db, cfg, acfg=None, lakes=None):
    """Return route(path, query_string) -> (status, body_bytes, content_type).
    Framework-neutral: used by the stdlib server and by the WSGI app."""
    lakes = lakes if lakes is not None else load_lakes()
    acfg = acfg or AssessConfig()

    said = set()
    trace = getattr(cfg, "trace", None)

    def once(key, msg):
        if trace and key not in said:
            said.add(key)
            trace(msg)

    def route(path, query=""):
        if path in ("/", "/index.html"):
            if trace:
                trace("[web] A browser requested the page; sending the map (Leaflet is bundled, so no CDN is needed).")
            return 200, _page(cfg).encode(), "text/html; charset=utf-8"
        if path == "/about":
            return 200, ABOUT.encode(), "text/html; charset=utf-8"
        if path == "/health":
            return _json(200, {"status": "ok", "demo": bool(getattr(cfg, "demo", False))})
        if path == "/favicon.ico":
            return 204, b"", "image/x-icon"
        if path.startswith("/static/"):
            return _static(path)
        qs = parse_qs(query)
        if path == "/api/quakes":
            once("quakes", "[web] The page asked /api/quakes: reading stored quakes from the database "
                           "(it refreshes every 20 s; logged once).")
            try:
                days = _days(qs)
                mm = _num(qs, "min_mag", 0.0, -5, 12)
            except ValueError:
                return _json(400, {"error": "bad params"})
            return _json(200, {"quakes": db.recent(days, mm), "alert_min_mag": cfg.alert_min_magnitude})
        if path == "/api/assess":
            try:
                lat = _num(qs, "lat", None, -90, 90)
                lon = _num(qs, "lon", None, -180, 180)
                mag = _num(qs, "mag", None, 0, 10)
                depth = _num(qs, "depth", acfg.default_depth_km, 0, 700)
            except ValueError as e:
                return _json(400, {"error": f"bad or missing parameter: {e}"})
            q = Quake("whatif", "web", "2000-01-01T00:00:00Z", lat, lon, depth, mag, "Mw", "Scenario")
            if trace:
                trace(f"\n[web] What-if request from the browser: M{mag:g} at ({lat:.3f}, {lon:.3f}), depth {depth:g} km")
                from .explain import explain_quake
                res = explain_quake(q, lakes, acfg, say=trace)
                trace("  -> sent the result back to the browser (map lines and list).\n")
            else:
                res = assess_quake(q, lakes, acfg)
            return _json(200, {"reference_pga_g": acfg.failure_pga_g,
                               "assessments": [r.as_dict() for r in res]})
        if path == "/api/lakes":
            once("lakes", "[web] The page asked /api/lakes: joining the 47 lakes with their stored alerts "
                          "(logged once).")
            try:
                days = _days(qs)
            except ValueError:
                return _json(400, {"error": "bad params"})
            by_id = {l.lake_id: l for l in lakes}
            rows = db.recent_lake_alerts(days)
            per_lake, alerts = {}, []
            for r in rows:
                lk = by_id.get(r["lake_id"])
                if not lk:
                    continue
                a = {"event_id": r["event_id"], "lake_id": lk.lake_id, "lake_name": lk.name,
                     "rank": lk.rank, "country": lk.country, "lake_lat": lk.lat, "lake_lon": lk.lon,
                     "level": r["level"], "mag": r["mag"], "place": r["place"],
                     "time_utc": r["time_utc"], "qlat": r["qlat"], "qlon": r["qlon"],
                     "dist_km": r["dist_km"], "pga_med_g": r["pga_med_g"],
                     "pga_hi_g": r["pga_hi_g"], "fraction": r["fraction"]}
                alerts.append(a)
                per_lake.setdefault(lk.lake_id, []).append(a)
            for k in per_lake:
                per_lake[k].sort(key=lambda x: x["level"], reverse=True)
            out = [dict(l.as_dict(), alerts=per_lake.get(l.lake_id, [])) for l in lakes]
            alerts.sort(key=lambda x: (x["time_utc"], x["level"]), reverse=True)
            return _json(200, {"lakes": out, "alerts": alerts})
        return 404, b"not found", "text/plain"
    return route


def make_handler(db, cfg, acfg=None):
    route = make_router(db, cfg, acfg)

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            u = urlparse(self.path)
            code, body, ctype = route(u.path, u.query)
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
    return H


def wsgi_app(db, cfg, acfg=None):
    """WSGI callable. Mount it in Flask/Django/FastAPI or run it with gunicorn/waitress."""
    route = make_router(db, cfg, acfg)

    def app(environ, start_response):
        if environ.get("REQUEST_METHOD") not in ("GET", "HEAD"):
            start_response("405 Method Not Allowed", [("Content-Type", "text/plain")])
            return [b"method not allowed"]
        code, body, ctype = route(environ.get("PATH_INFO", "/"), environ.get("QUERY_STRING", ""))
        start_response(f"{code} {HTTPStatus(code).phrase}", [
            ("Content-Type", ctype), ("Content-Length", str(len(body))), ("Cache-Control", "no-store")])
        return [b"" if environ["REQUEST_METHOD"] == "HEAD" else body]
    return app


def serve(db, cfg, background=True, acfg=None):
    srv = ThreadingHTTPServer((cfg.host, cfg.port), make_handler(db, cfg, acfg))
    if background:
        threading.Thread(target=srv.serve_forever, daemon=True).start()
    else:
        srv.serve_forever()
    return srv
