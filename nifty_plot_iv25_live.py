from pymongo import MongoClient
from datetime import datetime, date
import os, math, json, time, sys

# ---------------- MongoDB ----------------
mongo_uri       = "mongodb://135.0.57.156:27017"
instrument_name = "NIFTY"

client          = MongoClient(mongo_uri)
collection_iv25 = client["IV25_DATA"][f"IV25_Collection_{instrument_name}"]

# ---------------- Output ----------------
# OUT_DIR = "/home/report/devstudio/Prashant/skew_delta"
# OUT_DIR = "/mnt/novel_g/Skew/IV_New/Graph Real/SkewResidual_delta/new"
OUT_DIR = "/mnt/novel_g/Skew/IV_New/Graph Real/SkewResidual_delta"


def _dt(val):
    if isinstance(val, datetime): return val.isoformat()
    if isinstance(val, str):
        for fmt in ("%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%d %H:%M:%S.%f",
                    "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
            try: return datetime.strptime(val, fmt).isoformat()
            except ValueError: pass
    return None

def _f(v):
    try:
        f = float(v)
        return None if math.isnan(f) else f
    except: return None


def get_data():
    today = date.today().strftime("%Y-%m-%d")
    rows  = []
    for e in collection_iv25.find({"date": today},
                {"_id":0,"datetime":1,"put_25d_iv":1,
                 "call_25d_iv":1,"atm_iv":1,"syn_fut":1}):
        dt = _dt(e.get("datetime"))
        p, c, a, s = _f(e.get("put_25d_iv")), _f(e.get("call_25d_iv")), \
                     _f(e.get("atm_iv")),      _f(e.get("syn_fut"))
        if None in (dt, p, c, a, s): continue
        rows.append({
            "datetime": dt,
            "put_25d_iv": p, "call_25d_iv": c, "atm_iv": a, "syn_fut": s,
            "call_minus_atm":  round(c-a, 6),
            "put_minus_atm":   round(p-a, 6),
            "put_minus_call":  round(p-c, 6),
            "call_div_atm":    round(c/a, 6) if a else None,
            "put_div_atm":     round(p/a, 6) if a else None,
            "put_div_call":    round(p/c, 6) if c else None,
        })
    rows.sort(key=lambda x: x["datetime"])
    return rows


def generate():
    today     = date.today().strftime("%Y-%m-%d")
    data      = get_data()
    json_data = json.dumps(data)
    inst      = instrument_name

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<title>{inst} IV25 Dashboard</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/chartjs-adapter-date-fns@3.0.0/dist/chartjs-adapter-date-fns.bundle.min.js"></script>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{background:#111;color:#eee;font-family:Arial,sans-serif;user-select:none}}
.page{{padding:10px 14px 30px}}
h1{{font-size:21px;color:#fff;margin-bottom:14px}}
.block{{margin-bottom:26px}}
.hdr{{display:flex;align-items:center;gap:8px;margin-bottom:6px}}
.title{{flex:1;font-size:14px;font-weight:bold;color:#ccc}}
.btn{{padding:4px 11px;background:#2a2a2a;color:#bbb;border:1px solid #444;
      border-radius:4px;cursor:pointer;font-size:12px}}
.btn:hover{{background:#383838;color:#fff}}
.btn.on{{background:#1a6aff;color:#fff;border-color:#1a6aff}}
/* The wrap holds the chart div + overlay canvas stacked */
.wrap{{position:relative;width:100%;height:72vh;min-height:560px}}
.chart-div{{width:100%;height:100%}}
canvas.ov{{position:absolute;top:0;left:0;width:100%;height:100%;cursor:crosshair}}
</style>
</head>
<body>
<div class="page">
<h1>{inst}: IV25 Dashboard</h1>

<div class="block">
  <div class="hdr">
    <span class="title">Chart 1 — Put 25&Delta; IV / Call 25&Delta; IV / ATM IV &amp; SYN_FUT</span>
    <button class="btn on" id="mb0s" onclick="setMode(0,'sel')">&#x2B1A; Select Zoom</button>
    <button class="btn"    id="mb0p" onclick="setMode(0,'pan')">&#10021; Pan</button>
    <button class="btn"               onclick="resetZoom(0)">&#8634; Reset</button>
  </div>
  <div class="wrap"><div class="chart-div"><canvas id="c0"></canvas></div><canvas class="ov" id="ov0"></canvas></div>
</div>

<div class="block">
  <div class="hdr">
    <span class="title">Chart 2 — Call25&Delta;&minus;ATM / Put25&Delta;&minus;ATM / Put25&Delta;&minus;Call25&Delta; &amp; SYN_FUT</span>
    <button class="btn on" id="mb1s" onclick="setMode(1,'sel')">&#x2B1A; Select Zoom</button>
    <button class="btn"    id="mb1p" onclick="setMode(1,'pan')">&#10021; Pan</button>
    <button class="btn"               onclick="resetZoom(1)">&#8634; Reset</button>
  </div>
  <div class="wrap"><div class="chart-div"><canvas id="c1"></canvas></div><canvas class="ov" id="ov1"></canvas></div>
</div>

<div class="block">
  <div class="hdr">
    <span class="title">Chart 3 — Call25&Delta;/ATM / Put25&Delta;/ATM / Put25&Delta;/Call25&Delta; &amp; SYN_FUT</span>
    <button class="btn on" id="mb2s" onclick="setMode(2,'sel')">&#x2B1A; Select Zoom</button>
    <button class="btn"    id="mb2p" onclick="setMode(2,'pan')">&#10021; Pan</button>
    <button class="btn"               onclick="resetZoom(2)">&#8634; Reset</button>
  </div>
  <div class="wrap"><div class="chart-div"><canvas id="c2"></canvas></div><canvas class="ov" id="ov2"></canvas></div>
</div>
</div>

<script>
const S = {json_data};
const charts = [], orig = [], modes = ['sel','sel','sel'];

/* ── chart factory ── */
function mkChart(id, datasets, yLabel) {{
  return new Chart(document.getElementById(id), {{
    type:'line',
    data:{{ labels: S.map(d=>new Date(d.datetime)), datasets }},
    options:{{
      responsive:true, maintainAspectRatio:false, animation:false,
      interaction:{{mode:'index',intersect:false}},
      plugins:{{
        legend:{{display:true,labels:{{color:'#ddd',boxWidth:14}}}},
        tooltip:{{titleColor:'#fff',bodyColor:'#fff',
                  backgroundColor:'rgba(10,10,10,0.93)',
                  borderColor:'#555',borderWidth:1}}
      }},
      elements:{{line:{{tension:0}}}},
      scales:{{
        x:{{type:'time',time:{{unit:'minute',displayFormats:{{minute:'HH:mm'}}}},
            ticks:{{color:'#aaa',maxRotation:0,autoSkip:true}},
            grid:{{color:'#1c1c1c'}},
            title:{{display:true,text:'Time',color:'#bbb'}}}},
        y:{{type:'linear',position:'left',
            ticks:{{color:'#aaa'}},grid:{{color:'#1c1c1c'}},
            title:{{display:true,text:yLabel,color:'#bbb'}}}},
        y1:{{type:'linear',position:'right',
             ticks:{{color:'#aaa'}},
             title:{{display:true,text:'SYN_FUT',color:'#bbb'}},
             grid:{{drawOnChartArea:false}}}}
      }}
    }}
  }});
}}

function pt(last, col) {{
  return {{
    pointRadius: ctx => ctx.dataIndex===last ? 6 : 1.5,
    pointBackgroundColor: ctx => ctx.dataIndex===last ? 'orange' : col,
    pointHoverRadius:6
  }};
}}
function syn(last) {{
  return {{label:'{inst} SYN_FUT',data:S.map(d=>d.syn_fut),
           borderColor:'red',borderWidth:2,fill:false,yAxisID:'y1',
           spanGaps:false,...pt(last,'red')}};
}}

if (S && S.length > 0) {{
  const L = S.length-1;

  charts.push(mkChart('c0',[
    {{label:'{inst} put_25d_iv', data:S.map(d=>d.put_25d_iv), borderColor:'#bb33ff',borderWidth:2,fill:false,yAxisID:'y',spanGaps:false,...pt(L,'#bb33ff')}},
    {{label:'{inst} call_25d_iv',data:S.map(d=>d.call_25d_iv),borderColor:'#00ff66',borderWidth:2,fill:false,yAxisID:'y',spanGaps:false,...pt(L,'#00ff66')}},
    {{label:'{inst} atm_iv(50\u0394)',data:S.map(d=>d.atm_iv),  borderColor:'#ffdd00',borderWidth:2,fill:false,yAxisID:'y',spanGaps:false,...pt(L,'#ffdd00')}},
    syn(L)
  ],'IV (Put25\u0394 / Call25\u0394 / ATM)'));

  charts.push(mkChart('c1',[
    {{label:'{inst} call\u2212atm',      data:S.map(d=>d.call_minus_atm), borderColor:'#00ff66',borderWidth:2,fill:false,yAxisID:'y',spanGaps:false,...pt(L,'#00ff66')}},
    {{label:'{inst} put\u2212atm',       data:S.map(d=>d.put_minus_atm),  borderColor:'#bb33ff',borderWidth:2,fill:false,yAxisID:'y',spanGaps:false,...pt(L,'#bb33ff')}},
    {{label:'{inst} put\u2212call',      data:S.map(d=>d.put_minus_call), borderColor:'#00cfff',borderWidth:2,fill:false,yAxisID:'y',spanGaps:false,...pt(L,'#00cfff')}},
    syn(L)
  ],'IV Difference'));

  charts.push(mkChart('c2',[
    {{label:'{inst} call/atm',  data:S.map(d=>d.call_div_atm),  borderColor:'#00ff66',borderWidth:2,fill:false,yAxisID:'y',spanGaps:false,...pt(L,'#00ff66')}},
    {{label:'{inst} put/atm',   data:S.map(d=>d.put_div_atm),   borderColor:'#bb33ff',borderWidth:2,fill:false,yAxisID:'y',spanGaps:false,...pt(L,'#bb33ff')}},
    {{label:'{inst} put/call',  data:S.map(d=>d.put_div_call),  borderColor:'#00cfff',borderWidth:2,fill:false,yAxisID:'y',spanGaps:false,...pt(L,'#00cfff')}},
    syn(L)
  ],'IV Ratio'));

  /* store original limits after first render */
  requestAnimationFrame(()=>{{
    charts.forEach((ch,i)=>{{ orig[i] = getLimits(ch); }});
  }});

  [0,1,2].forEach(i => attachOverlay(i));
}}

/* ── axis helpers ── */
function getLimits(ch) {{
  return {{
    xMin:ch.scales.x.min,   xMax:ch.scales.x.max,
    yMin:ch.scales.y.min,   yMax:ch.scales.y.max,
    y1Min:ch.scales.y1.min, y1Max:ch.scales.y1.max
  }};
}}
function setLimits(ch, lim) {{
  ch.options.scales.x.min  = lim.xMin;  ch.options.scales.x.max  = lim.xMax;
  ch.options.scales.y.min  = lim.yMin;  ch.options.scales.y.max  = lim.yMax;
  ch.options.scales.y1.min = lim.y1Min; ch.options.scales.y1.max = lim.y1Max;
  ch.update('none');
}}
function resetZoom(i) {{ if(orig[i]) setLimits(charts[i], orig[i]); }}
function setMode(i,m) {{
  modes[i]=m;
  document.getElementById('mb'+i+'s').classList.toggle('on', m==='sel');
  document.getElementById('mb'+i+'p').classList.toggle('on', m==='pan');
  document.getElementById('ov'+i).style.cursor = m==='pan'?'grab':'crosshair';
}}

/* ── overlay ── */
function attachOverlay(ci) {{
  const ov   = document.getElementById('ov'+ci);
  const octx = ov.getContext('2d');
  let drag=false, inside=false;
  let sx=0,sy=0, cx=0,cy=0, lx=0,ly=0;  /* all in CSS px */

  /* CSS px relative to overlay element */
  function pos(e) {{
    const r=ov.getBoundingClientRect(), s=e.touches?e.touches[0]:e;
    return {{ x:s.clientX-r.left, y:s.clientY-r.top }};
  }}

  /* CSS px → data value via chart scales
     Chart.js getValueForPixel expects canvas px (physical),
     so we scale by devicePixelRatio */
  function toData(ch, cssx, cssy) {{
    const r   = ov.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    const cpx = cssx / r.width  * ch.canvas.width;
    const cpy = cssy / r.height * ch.canvas.height;
    return {{
      x:  ch.scales.x.getValueForPixel(cpx),
      y:  ch.scales.y.getValueForPixel(cpy),
      y1: ch.scales.y1.getValueForPixel(cpy)
    }};
  }}

  /* draw rubber-band on overlay — overlay canvas px = CSS px * devicePixelRatio */
  function syncSize() {{
    const r=ov.getBoundingClientRect(), dpr=window.devicePixelRatio||1;
    ov.width  = r.width  * dpr;
    ov.height = r.height * dpr;
    octx.scale(dpr, dpr);
  }}

  function drawSel(x0,y0,x1,y1) {{
    const r=ov.getBoundingClientRect();
    octx.clearRect(0,0,r.width,r.height);
    const rx=Math.min(x0,x1), ry=Math.min(y0,y1);
    const rw=Math.abs(x1-x0), rh=Math.abs(y1-y0);
    /* grey outside */
    octx.fillStyle='rgba(0,0,0,0.45)';
    octx.fillRect(0,    0,    r.width, ry);
    octx.fillRect(0,    ry+rh,r.width, r.height);
    octx.fillRect(0,    ry,   rx,      rh);
    octx.fillRect(rx+rw,ry,   r.width, rh);
    /* selection box border */
    octx.strokeStyle='rgba(255,255,255,0.85)';
    octx.lineWidth=1.5;
    octx.strokeRect(rx,ry,rw,rh);
    /* corner brackets */
    const cs=8;
    [[rx,ry],[rx+rw,ry],[rx,ry+rh],[rx+rw,ry+rh]].forEach(([bx,by])=>{{
      const sx2=bx===rx?1:-1, sy2=by===ry?1:-1;
      octx.beginPath();
      octx.moveTo(bx+sx2*cs,by); octx.lineTo(bx,by); octx.lineTo(bx,by+sy2*cs);
      octx.stroke();
    }});
  }}

  ov.addEventListener('mouseenter',()=>inside=true);
  ov.addEventListener('mouseleave',()=>{{ inside=false; if(drag){{drag=false;octx.clearRect(0,0,ov.width,ov.height);}} }});

  ov.addEventListener('mousedown', e=>{{
    e.preventDefault();
    const p=pos(e); sx=cx=lx=p.x; sy=cy=ly=p.y; drag=true;
    if(modes[ci]==='pan') ov.style.cursor='grabbing';
  }});

  ov.addEventListener('mousemove', e=>{{
    if(!drag) return; e.preventDefault();
    const p=pos(e); cx=p.x; cy=p.y;
    const ch=charts[ci];
    if(modes[ci]==='sel') {{
      syncSize();
      drawSel(sx,sy,cx,cy);
    }} else {{
      const dx=cx-lx, dy=cy-ly;
      const r=ov.getBoundingClientRect();
      const xR=ch.scales.x.max-ch.scales.x.min;
      const yR=ch.scales.y.max-ch.scales.y.min;
      const y1R=ch.scales.y1.max-ch.scales.y1.min;
      ch.options.scales.x.min  -= dx/r.width *xR;
      ch.options.scales.x.max  -= dx/r.width *xR;
      ch.options.scales.y.min  += dy/r.height*yR;
      ch.options.scales.y.max  += dy/r.height*yR;
      ch.options.scales.y1.min += dy/r.height*y1R;
      ch.options.scales.y1.max += dy/r.height*y1R;
      ch.update('none');
      lx=cx; ly=cy;
    }}
  }});

  ov.addEventListener('mouseup', e=>{{
    if(!drag) return; drag=false;
    octx.clearRect(0,0,ov.width,ov.height);
    if(modes[ci]==='sel') {{
      const x0=Math.min(sx,cx), x1=Math.max(sx,cx);
      const y0=Math.min(sy,cy), y1=Math.max(sy,cy);
      if(x1-x0<8||y1-y0<8) return;
      const ch=charts[ci];
      const d0=toData(ch,x0,y0), d1=toData(ch,x1,y1);
      ch.options.scales.x.min  = Math.min(d0.x, d1.x);
      ch.options.scales.x.max  = Math.max(d0.x, d1.x);
      ch.options.scales.y.min  = Math.min(d0.y, d1.y);   /* top of box = higher Y css = lower value */
      ch.options.scales.y.max  = Math.max(d0.y, d1.y);
      ch.options.scales.y1.min = Math.min(d0.y1,d1.y1);
      ch.options.scales.y1.max = Math.max(d0.y1,d1.y1);
      ch.update('none');
    }} else {{
      ov.style.cursor='grab';
    }}
  }});

  /* scroll = normal page scroll (no zoom on wheel) */
}}
</script>
</body>
</html>"""

    for name in [f"IV25_{instrument_name}_daily.html",
                 f"IV25_{instrument_name}_{today}.html"]:
        path = os.path.join(OUT_DIR, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(html)
        print(f"✅ {path}")


def run():
    while True:
        now = time.localtime()
        if now.tm_hour > 18 or (now.tm_hour == 18 and now.tm_min >= 30):
            print("Good Bye!"); sys.exit(0)
        generate()
        time.sleep(30)


if __name__ == "__main__":
    os.makedirs(OUT_DIR, exist_ok=True)
    print("Starting IV25 generator...")
    run()
