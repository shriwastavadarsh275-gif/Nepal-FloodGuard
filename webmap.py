"""Tiny HTTP server: interactive Leaflet map + JSON API backed by the SQLite DB."""
import json
import threading
from .lakes import load_lakes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

PAGE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Nepal Earthquake Monitor</title>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.css">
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
 @media(max-width:700px){#wrap{flex-direction:column-reverse}#side{width:auto;height:40%}}
</style></head><body>
<div id="toast"></div><div id="toast2"></div>
<div id="wrap">
 <div id="side">
  <div id="head">
   <h1>Nepal &amp; surroundings &mdash; earthquakes</h1>
   <div class="row">Min magnitude <input id="mm" type="range" min="0" max="7" step="0.5" value="0"><b id="mmv">0</b></div>
   <div class="row">Period
     <select id="days"><option value="1">24 hours</option><option value="7">7 days</option>
     <option value="30" selected>30 days</option><option value="365">1 year</option></select>
     <label><input type="checkbox" id="sound" checked> sound</label></div>
   <div id="status">loading…</div>
  </div>
  <div id="lakebox"><h2>&#9888; Glacial-lake alerts (screening, not probability)</h2><div id="lakealerts"><div class="la">none in this period</div></div></div>
  <div id="list"></div>
 </div>
 <div id="map"></div>
</div>
<script src="https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.js"></script>
<script>
const NPT_MS = (5*60+45)*60000;
const map = L.map('map').setView([28.3, 84.1], 6);
const osm = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:18,attribution:'&copy; OpenStreetMap'}).addTo(map);
const topo = L.tileLayer('https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png',{maxZoom:17,attribution:'&copy; OpenTopoMap'});
L.control.layers({'Street':osm,'Terrain':topo}).addTo(map);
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
    m.bindPopup(`<b>M${q.mag??'?'} ${q.mag_type||''}</b><br>${q.place}<br>${npt(q.time_utc)} (${ago(q.time_utc)})<br>
      Depth: ${q.depth_km??'?'} km<br>Lat/Lon: ${q.lat.toFixed(3)}, ${q.lon.toFixed(3)}<br><small>${q.source}</small>`);
    m.bindTooltip(`M${q.mag??'?'} · ${q.place}`);
    markers[q.event_id]=m;
    const d=document.createElement('div');d.className='item';
    d.innerHTML=`<div class="mag" style="background:${color(q.mag||0)};color:${(q.mag||0)<4?'#222':'#fff'}">${q.mag!=null?q.mag.toFixed(1):'?'}</div>
      <div><div class="place">${q.place}</div><div class="meta">${npt(q.time_utc)} · ${ago(q.time_utc)}<br>depth ${q.depth_km??'?'} km</div></div>`;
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
    m.bindTooltip(`Rank ${l.rank} lake: ${l.name}`);
    m.bindPopup(`<b>${l.name}</b><br>Hazard rank <b>${l.rank}</b> (I = highest) &middot; ${l.country}<br>${l.basin} / ${l.sub_basin}<br>
      <small>${l.description}</small>`+(a?`<hr><b style="color:${LC[a.level]}">${LN[a.level]}</b>: M${a.mag.toFixed(1)} ${a.place}<br>
      ${a.dist_km.toFixed(0)} km away; est. PGA ${a.pga_hi_g.toFixed(3)} g (+1&sigma;) = ${(a.fraction*100).toFixed(0)}% of 0.5 g<br>${npt(a.time_utc)}`:
      `<hr><small>No alert in this period</small>`));
    lakeMarkers[l.lake_id]=m;
  });
  const box=document.getElementById('lakealerts'); box.innerHTML='';
  if(!d.alerts.length) box.innerHTML='<div class="la">none in this period</div>';
  d.alerts.forEach(a=>{
    const el=document.createElement('div'); el.className='la';
    el.innerHTML=`<span class="lv" style="background:${LC[a.level]}">${LN[a.level]}</span><b>${a.lake_name}</b> (Rank ${a.rank}, ${a.country})<br>
      M${a.mag.toFixed(1)} ${a.place} &middot; ${a.dist_km.toFixed(0)} km &middot; ${(a.fraction*100).toFixed(0)}% of 0.5 g<br>
      <span style="color:#777">${npt(a.time_utc)} &middot; ${ago(a.time_utc)}</span>`;
    el.onclick=()=>{lineLayer.clearLayers();
      L.polyline([[a.qlat,a.qlon],[a.lake_lat,a.lake_lon]],{color:LC[a.level],weight:3,dashArray:'6'}).addTo(lineLayer);
      map.fitBounds([[a.qlat,a.qlon],[a.lake_lat,a.lake_lon]],{padding:[60,60]});
      const m=lakeMarkers[a.lake_id]; if(m) m.openPopup();};
    box.appendChild(el);
  });
  if(knownLA!==null) d.alerts.filter(a=>!knownLA.has(a.event_id+a.lake_id+a.level)&&(Date.now()-new Date(a.time_utc))<86400000)
    .forEach(a=>{const t=document.getElementById('toast2');
      t.innerHTML=`&#9888; LAKE ALERT (${LN[a.level]}): Rank ${a.rank} ${a.lake_name} &mdash; M${a.mag.toFixed(1)} ${a.place}, ${a.dist_km.toFixed(0)} km away.<br><small>Screening level only, not an outburst probability.</small>`;
      t.style.display='block'; t.onclick=()=>{t.style.display='none';el_focus(a)}; setTimeout(()=>t.style.display='none',30000);
      if(document.getElementById('sound').checked){beep();setTimeout(beep,450);}});
  knownLA=new Set(d.alerts.map(a=>a.event_id+a.lake_id+a.level));
}
function el_focus(a){const m=lakeMarkers[a.lake_id]; if(m){map.flyTo(m.getLatLng(),9); m.openPopup();}}
document.getElementById('mm').oninput=e=>{document.getElementById('mmv').textContent=e.target.value;known=null;load();};
document.getElementById('days').onchange=()=>{known=null;knownLA=null;load();loadLakes();};
load(); loadLakes(); setInterval(load,20000); setInterval(loadLakes,20000);
</script></body></html>"""


def make_handler(db, cfg):
    lakes = load_lakes()
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):  # keep the console clean for alerts
            pass

        def _send(self, code, body, ctype):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            u = urlparse(self.path)
            if u.path in ("/", "/index.html"):
                return self._send(200, PAGE.encode(), "text/html; charset=utf-8")
            if u.path == "/api/quakes":
                qs = parse_qs(u.query)
                try:
                    days = float(qs.get("days", ["30"])[0])
                    mm = float(qs.get("min_mag", ["0"])[0])
                except ValueError:
                    return self._send(400, b'{"error":"bad params"}', "application/json")
                body = json.dumps({"quakes": db.recent(days, mm),
                                   "alert_min_mag": cfg.alert_min_magnitude}).encode()
                return self._send(200, body, "application/json")
            if u.path == "/api/lakes":
                try:
                    days = float(parse_qs(u.query).get("days", ["30"])[0])
                except ValueError:
                    return self._send(400, b'{"error":"bad params"}', "application/json")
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
                for k in per_lake:  # most urgent first, then most recent
                    per_lake[k].sort(key=lambda x: (-x["level"], x["time_utc"]), reverse=False)
                    per_lake[k].sort(key=lambda x: x["level"], reverse=True)
                out = [dict(l.as_dict(), alerts=per_lake.get(l.lake_id, [])) for l in lakes]
                alerts.sort(key=lambda x: (x["time_utc"], x["level"]), reverse=True)
                return self._send(200, json.dumps({"lakes": out, "alerts": alerts}).encode(),
                                  "application/json")
            self._send(404, b"not found", "text/plain")

    return H


def serve(db, cfg, background=True):
    srv = ThreadingHTTPServer((cfg.host, cfg.port), make_handler(db, cfg))
    if background:
        threading.Thread(target=srv.serve_forever, daemon=True).start()
    else:
        srv.serve_forever()
    return srv
