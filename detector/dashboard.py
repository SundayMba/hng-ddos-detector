import time

import psutil
from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from state import STATE

app = FastAPI(title="HNG Anomaly Detector Dashboard")


def _prune_queue(q, now_ts: float, window: int):
    while q and now_ts - q[0] > window:
        q.popleft()


def _prune_windows(window: int):
    now_ts = time.time()
    _prune_queue(STATE.global_window, now_ts, window)
    _prune_queue(STATE.global_error_window, now_ts, window)

    for mapping in (STATE.ip_windows, STATE.ip_error_windows):
        stale_ips = []
        for ip, q in mapping.items():
            _prune_queue(q, now_ts, window)
            if not q:
                stale_ips.append(ip)
        for ip in stale_ips:
            del mapping[ip]


def snapshot():
    window = 60
    _prune_windows(window)

    top_ips = sorted(
        [
            {
                "ip": ip,
                "requests_last_60s": len(q),
                "req_per_sec": round(len(q) / window, 4),
            }
            for ip, q in STATE.ip_windows.items()
        ],
        key=lambda item: item["requests_last_60s"],
        reverse=True,
    )[:10]

    return {
        "status": "running",
        "uptime_seconds": int(time.time() - STATE.start_time),
        "lines_processed": STATE.total_lines_processed,
        "global_req_per_sec": round(len(STATE.global_window) / window, 4),
        "top_10_source_ips": top_ips,
        "banned_ips": dict(STATE.banned_ips),
        "cpu_percent": psutil.cpu_percent(),
        "memory_percent": psutil.virtual_memory().percent,
        "effective_mean": STATE.effective_mean,
        "effective_stddev": STATE.effective_stddev,
        "effective_error_mean": STATE.effective_error_mean,
        "baseline_history": list(STATE.baseline_history)[-120:],
        "audit_log": list(STATE.audit_entries)[-50:],
    }


@app.get("/api/metrics")
def metrics():
    return snapshot()


@app.get("/", response_class=HTMLResponse)
def home():
    return """
<!doctype html>
<html>
<head>
  <meta charset='utf-8'>
  <meta name='viewport' content='width=device-width, initial-scale=1'>
  <title>HNG Anomaly Detector</title>
  <style>
    body { font-family: Arial, sans-serif; background: #0f172a; color: #e5e7eb; margin: 0; padding: 24px; }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 16px; }
    .card { background: #111827; border: 1px solid #334155; border-radius: 14px; padding: 16px; }
    .value { font-size: 32px; font-weight: 700; }
    table { width: 100%; border-collapse: collapse; margin-top: 8px; }
    td, th { border-bottom: 1px solid #334155; padding: 8px; text-align: left; }
    pre { white-space: pre-wrap; word-break: break-word; }
    canvas { width: 100%; height: 240px; background: #0b1220; border-radius: 12px; display: block; }
    .legend { display: flex; gap: 16px; margin-top: 8px; font-size: 14px; color: #cbd5e1; }
    .legend span::before { content: ''; display: inline-block; width: 12px; height: 12px; border-radius: 999px; margin-right: 8px; vertical-align: middle; }
    .legend .mean::before { background: #38bdf8; }
    .legend .std::before { background: #f59e0b; }
  </style>
</head>
<body>
  <h1>HNG Anomaly Detector Dashboard</h1>
  <p>Refreshes every 3 seconds.</p>
  <div class='grid'>
    <div class='card'><h3>Global req/s</h3><div class='value' id='global'>0</div></div>
    <div class='card'><h3>CPU</h3><div class='value' id='cpu'>0%</div></div>
    <div class='card'><h3>Memory</h3><div class='value' id='memory'>0%</div></div>
    <div class='card'><h3>Uptime</h3><div class='value' id='uptime'>0s</div></div>
    <div class='card'><h3>Mean / Stddev</h3><div class='value' id='baseline'>0 / 0</div></div>
    <div class='card'><h3>Banned IPs</h3><div class='value' id='bannedCount'>0</div></div>
  </div>

  <div class='card' style='margin-top:16px'>
    <h2>Top 10 Source IPs</h2>
    <table><thead><tr><th>IP</th><th>Requests last 60s</th><th>Req/s</th></tr></thead><tbody id='topIps'></tbody></table>
  </div>

  <div class='card' style='margin-top:16px'>
    <h2>Baseline Graph</h2>
    <canvas id='baselineChart' width='960' height='240'></canvas>
    <div class='legend'>
      <span class='mean'>Effective mean</span>
      <span class='std'>Effective stddev</span>
    </div>
  </div>

  <div class='card' style='margin-top:16px'>
    <h2>Banned IPs</h2>
    <pre id='banned'></pre>
  </div>

  <div class='card' style='margin-top:16px'>
    <h2>Audit Log</h2>
    <pre id='audit'></pre>
  </div>

<script>
function renderBaseline(history) {
  const canvas = document.getElementById('baselineChart');
  const ctx = canvas.getContext('2d');
  const width = canvas.width;
  const height = canvas.height;
  const padding = 24;

  ctx.clearRect(0, 0, width, height);
  ctx.fillStyle = '#0b1220';
  ctx.fillRect(0, 0, width, height);

  if (!history.length) {
    ctx.fillStyle = '#94a3b8';
    ctx.font = '16px Arial';
    ctx.fillText('No baseline history yet.', padding, height / 2);
    return;
  }

  const meanValues = history.map(point => point.effective_mean);
  const stdValues = history.map(point => point.effective_stddev);
  const maxValue = Math.max(...meanValues, ...stdValues, 1);
  const plotWidth = width - (padding * 2);
  const plotHeight = height - (padding * 2);

  ctx.strokeStyle = '#1e293b';
  ctx.lineWidth = 1;
  for (let i = 0; i <= 4; i += 1) {
    const y = padding + ((plotHeight / 4) * i);
    ctx.beginPath();
    ctx.moveTo(padding, y);
    ctx.lineTo(width - padding, y);
    ctx.stroke();
  }

  function drawLine(values, color) {
    ctx.strokeStyle = color;
    ctx.lineWidth = 2;
    ctx.beginPath();

    values.forEach((value, index) => {
      const x = padding + ((plotWidth * index) / Math.max(values.length - 1, 1));
      const y = height - padding - ((value / maxValue) * plotHeight);
      if (index === 0) {
        ctx.moveTo(x, y);
      } else {
        ctx.lineTo(x, y);
      }
    });

    ctx.stroke();
  }

  drawLine(meanValues, '#38bdf8');
  drawLine(stdValues, '#f59e0b');

  ctx.fillStyle = '#cbd5e1';
  ctx.font = '12px Arial';
  ctx.fillText('0', 8, height - padding);
  ctx.fillText(maxValue.toFixed(2), 8, padding + 6);

  const latest = history[history.length - 1];
  const label = new Date(latest.timestamp * 1000).toLocaleTimeString();
  ctx.fillText(label, width - 88, height - 8);
}

async function load() {
  const res = await fetch('/api/metrics');
  const data = await res.json();
  document.getElementById('global').textContent = data.global_req_per_sec;
  document.getElementById('cpu').textContent = data.cpu_percent + '%';
  document.getElementById('memory').textContent = data.memory_percent + '%';
  document.getElementById('uptime').textContent = data.uptime_seconds + 's';
  document.getElementById('baseline').textContent = data.effective_mean + ' / ' + data.effective_stddev;
  document.getElementById('bannedCount').textContent = Object.keys(data.banned_ips).length;
  document.getElementById('banned').textContent = JSON.stringify(data.banned_ips, null, 2);
  document.getElementById('audit').textContent = data.audit_log.join('\\n');
  document.getElementById('topIps').innerHTML = data.top_10_source_ips.map(x => `<tr><td>${x.ip}</td><td>${x.requests_last_60s}</td><td>${x.req_per_sec}</td></tr>`).join('');
  renderBaseline(data.baseline_history);
}
load();
setInterval(load, 3000);
</script>
</body>
</html>
"""
