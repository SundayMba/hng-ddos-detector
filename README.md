# HNG DDoS / Anomaly Detection Starter

This project is for the HNG DevSecOps task where you must:

1. Run the provided Nextcloud image on a Linux VPS.
2. Put Nginx in front of it.
3. Make Nginx write JSON access logs to a shared Docker volume named `HNG-nginx-logs`.
4. Run your own Python or Go daemon that tails those logs in real time.
5. Detect unusual traffic automatically.
6. Block bad IPs with `iptables`.
7. Send Slack alerts.
8. Expose a live metrics dashboard on a domain or subdomain.

## What This Project Does

This repo already gives you the required building blocks:

- `docker-compose.yml`: starts Nextcloud, Nginx, and the detector.
- `nginx/nginx.conf`: reverse proxy with JSON access logs.
- `detector/`: Python daemon that tails logs, learns a baseline, detects anomalies, blocks IPs, unbans on backoff, sends Slack alerts, and serves a dashboard.

In plain English:

- Nextcloud is the app under attack.
- Nginx is the traffic gate in front of Nextcloud.
- The detector watches Nginx logs line by line.
- It learns what normal traffic looks like over time.
- If one IP suddenly becomes too aggressive, it gets blocked.
- If the whole site gets a traffic spike, you send an alert but do not globally block traffic.

## What I Verified And Corrected

This starter was close, but it had some real gaps. I corrected them:

- The rolling baseline now advances properly through quiet periods and records zero-request seconds instead of keeping stale traffic in memory.
- Global anomaly detection now supports both required conditions:
  - `z_score > 3.0`
  - `current_rate > 5x baseline_mean`
- Repeat offenders now actually escalate through the required backoff schedule:
  - 10 minutes
  - 30 minutes
  - 2 hours
  - permanent
- The dashboard now evicts stale request timestamps during idle periods so live metrics stay accurate.
- The dashboard now includes a visible baseline graph for the required screenshot.
- Nginx now logs `source_ip` from the trusted client address instead of blindly trusting any incoming `X-Forwarded-For` header.

## What This Project Is Asking You To Build

If the brief feels confusing, reduce it to this:

1. Keep a server online for 12 hours.
2. Let graders hit your public Nextcloud service.
3. Watch traffic in real time.
4. Decide what "normal" traffic looks like from recent history.
5. When traffic becomes abnormal:
   - block the abusive IP if it is a single-IP attack
   - alert Slack if it is a site-wide spike
6. Show your detector working on a live dashboard.

This is not just a web app task. It is a traffic-observability and automated-response task.

## Project Layout

```text
docker-compose.yml
nginx/
  nginx.conf
detector/
  main.py
  monitor.py
  baseline.py
  detector.py
  blocker.py
  unbanner.py
  notifier.py
  dashboard.py
  audit.py
  state.py
  utils.py
  config.yaml
  requirements.txt
docs/
screenshots/
README.md
```

## How The Detection Works

### Sliding Window

The detector keeps two rolling 60-second windows using `deque`:

- one per IP
- one global

Every new request timestamp is appended. Old timestamps older than 60 seconds are removed from the left side. Current request rate is:

```text
len(window) / 60
```

### Rolling Baseline

The detector keeps per-second request counts for the last 30 minutes.

- Recalculation interval: every 60 seconds
- Preferred source: current hour slot when it has enough samples
- Fallback source: rolling 30-minute samples
- Floor values:
  - mean floor: `0.2`
  - stddev floor: `0.5`

The baseline now records quiet seconds too, which matters because "normal" traffic is not only busy traffic. If you skip zero-request seconds, the mean stays artificially high and your anomaly detector becomes less trustworthy.

### Decision Logic

Per-IP anomaly:

- block if `ip_z_score > 3.0`
- or block if `ip_rate > 5x baseline_mean`
- or tighten thresholds if the IP's 4xx/5xx rate is at least `3x` the error baseline

Global anomaly:

- alert if `global_z_score > 3.0`
- or alert if `global_rate > 5x baseline_mean`
- do not globally block traffic

### Auto-Unban

Ban escalation is per source IP:

1. first offense: 10 minutes
2. second offense: 30 minutes
3. third offense: 2 hours
4. fourth offense and beyond: permanent

## Prerequisites

Minimum target server:

- Ubuntu 22.04 or later
- 2 vCPU
- 2 GB RAM
- public IP
- Docker Engine
- Docker Compose plugin
- optional host Nginx if you want the dashboard behind `metrics.yourdomain.com`

This project should be validated on a real Linux VPS. `iptables` behavior is a Linux-server concern, not a macOS laptop concern.

## Configuration

Edit [detector/config.yaml](/Users/ios/Downloads/hng-ddos-detector/detector/config.yaml):

```yaml
slack_webhook_url: "PASTE_YOUR_SLACK_WEBHOOK_HERE"
```

Important values:

- `log_file`: Nginx JSON access log path
- `sliding_window_seconds`: request-rate lookback
- `baseline_recalculation_seconds`: how often the mean/stddev refreshes
- `z_score_threshold`: anomaly threshold
- `baseline_multiplier`: 5x baseline check
- `unban_schedule_seconds`: 10m, 30m, 2h

## Run It

From the repo root:

```bash
docker compose up -d --build
docker ps
docker logs -f hng-detector
```

Services:

- Nextcloud: `http://YOUR_SERVER_IP:8080`
- Detector dashboard: `http://YOUR_SERVER_IP:9000`

## Expose The Dashboard On A Domain

The brief says the dashboard must be reachable on a domain or subdomain. A common setup is:

- Nextcloud stays on `http://YOUR_SERVER_IP:8080`
- dashboard is exposed on `http://metrics.yourdomain.com`

Use the example in [docs/host-nginx-dashboard.conf](/Users/ios/Downloads/hng-ddos-detector/docs/host-nginx-dashboard.conf).

Typical host setup:

```bash
sudo cp docs/host-nginx-dashboard.conf /etc/nginx/sites-available/hng-dashboard
sudo ln -s /etc/nginx/sites-available/hng-dashboard /etc/nginx/sites-enabled/hng-dashboard
sudo nginx -t
sudo systemctl reload nginx
```

Before that, update the `server_name` in the file to your real subdomain and create the DNS `A` record.

## Test Traffic

Single request:

```bash
curl http://YOUR_SERVER_IP:8080
```

Simple burst test:

```bash
for i in {1..500}; do curl -s http://YOUR_SERVER_IP:8080 > /dev/null & done
wait
```

Check bans:

```bash
sudo iptables -L -n
```

Check detector output:

```bash
docker logs -f hng-detector
```

## Files You Still Need To Fill Before Submission

This starter is not fully submission-ready until you replace placeholders with your own real data:

- `Server IP`
- `Metrics Dashboard URL`
- `GitHub Repo`
- `Blog Post URL`
- screenshots in `screenshots/`
- real Slack webhook

Suggested submission block:

```text
Server IP: YOUR_SERVER_IP
Metrics Dashboard URL: http://metrics.yourdomain.com
GitHub Repo: YOUR_PUBLIC_GITHUB_REPO
Blog Post: YOUR_PUBLIC_BLOG_POST
Language Choice: Python
Reason: Python made log parsing, deque-based windows, FastAPI dashboard, and monitoring logic quick to build and easy to explain.
```

## Required Screenshots

Save these under `screenshots/`:

1. `Tool-running.png`
2. `Ban-slack.png`
3. `Unban-slack.png`
4. `Global-alert-slack.png`
5. `Iptables-banned.png`
6. `Audit-log.png`
7. `Baseline-graph.png`

## What To Do Next

1. Get a Linux VPS.
2. Point a subdomain to it for the metrics dashboard.
3. Put your real Slack webhook into `detector/config.yaml`.
4. Run `docker compose up -d --build`.
5. Generate normal traffic and burst traffic.
6. Capture the required screenshots.
7. Write the beginner-friendly blog post.
8. Replace the README placeholders with your real links before submitting.
