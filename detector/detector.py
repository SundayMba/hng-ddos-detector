import time
from state import STATE


class DetectionEngine:
    def __init__(self, config, blocker, audit, notifier):
        self.config = config
        self.blocker = blocker
        self.audit = audit
        self.notifier = notifier
        self.last_global_alert = 0

    def _clean(self, q, now_ts):
        window = self.config["sliding_window_seconds"]
        while q and now_ts - q[0] > window:
            q.popleft()

    def _rate_exceeded_multiplier(self, current_rate: float, baseline_mean: float, multiplier: float) -> bool:
        return current_rate > baseline_mean * multiplier

    def observe(self, event: dict):
        ip = event["source_ip"]
        status = event["status"]
        is_error = 400 <= status <= 599
        now_ts = time.time()
        window = self.config["sliding_window_seconds"]

        STATE.ip_windows[ip].append(now_ts)
        STATE.global_window.append(now_ts)
        if is_error:
            STATE.ip_error_windows[ip].append(now_ts)
            STATE.global_error_window.append(now_ts)

        self._clean(STATE.ip_windows[ip], now_ts)
        self._clean(STATE.global_window, now_ts)
        self._clean(STATE.ip_error_windows[ip], now_ts)
        self._clean(STATE.global_error_window, now_ts)

        ip_rate = len(STATE.ip_windows[ip]) / window
        global_rate = len(STATE.global_window) / window
        ip_error_rate = len(STATE.ip_error_windows[ip]) / window

        mean = max(STATE.effective_mean, self.config["minimum_mean_floor"])
        stddev = max(STATE.effective_stddev, self.config["minimum_std_floor"])
        ip_z_score = (ip_rate - mean) / stddev
        global_z_score = (global_rate - mean) / stddev

        z_threshold = self.config["z_score_threshold"]
        multiplier = self.config["baseline_multiplier"]

        error_surge = ip_error_rate > max(STATE.effective_error_mean * self.config["error_surge_multiplier"], 0.1)
        if error_surge:
            z_threshold = max(2.0, z_threshold - 1.0)
            multiplier = max(3.0, multiplier - 2.0)

        # Per-IP anomalies are the only branch that blocks traffic.
        if ip_z_score > z_threshold:
            self.blocker.block(ip, f"IP z-score anomaly z={round(ip_z_score, 2)}", ip_rate)
        elif self._rate_exceeded_multiplier(ip_rate, mean, multiplier):
            self.blocker.block(ip, f"IP rate exceeded {multiplier}x baseline", ip_rate)
        elif error_surge and ip_rate > mean * 2:
            self.blocker.block(ip, "error surge tightened threshold", ip_rate)

        # Global anomalies alert only, but they should still honor both
        # acceptance-criteria conditions: z-score or baseline multiplier.
        global_condition = None
        if global_z_score > self.config["z_score_threshold"]:
            global_condition = f"global z-score anomaly z={round(global_z_score, 2)}"
        elif self._rate_exceeded_multiplier(global_rate, mean, self.config["baseline_multiplier"]):
            global_condition = f"global rate exceeded {self.config['baseline_multiplier']}x baseline"

        if global_condition and now_ts - self.last_global_alert > 30:
            self.last_global_alert = now_ts
            baseline = f"mean={STATE.effective_mean}, stddev={STATE.effective_stddev}"
            self.audit.write("GLOBAL_ALERT", "GLOBAL", global_condition, round(global_rate, 4), baseline, "-")
            self.notifier.send("🌍 GLOBAL TRAFFIC ANOMALY", {
                "condition": global_condition,
                "current_rate": f"{round(global_rate, 4)} req/s",
                "baseline": baseline,
            })
