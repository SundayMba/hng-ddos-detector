import statistics
import time
from datetime import datetime
from state import STATE


class BaselineEngine:
    def __init__(self, config, audit):
        self.config = config
        self.audit = audit
        self.last_recalculation = 0

    def _hour_key_for(self, second_ts: int) -> str:
        return datetime.utcfromtimestamp(second_ts).strftime("%Y-%m-%d-%H")

    def _append_sample(self, second_ts: int, request_count: int, error_count: int):
        hour_key = self._hour_key_for(second_ts)
        STATE.per_second_counts.append(request_count)
        STATE.per_second_error_counts.append(error_count)
        STATE.hourly_slots[hour_key]["samples"].append(request_count)
        STATE.hourly_slots[hour_key]["error_samples"].append(error_count)

    # Move the rolling baseline forward one full second at a time so quiet
    # periods contribute explicit zero-count samples instead of leaving stale
    # traffic in the baseline indefinitely.
    def _advance_completed_seconds(self, now_sec: int):
        if now_sec <= STATE.current_second:
            return

        self._append_sample(
            STATE.current_second,
            STATE.current_second_count,
            STATE.current_second_error_count,
        )

        for second_ts in range(STATE.current_second + 1, now_sec):
            self._append_sample(second_ts, 0, 0)

        STATE.current_second = now_sec
        STATE.current_second_count = 0
        STATE.current_second_error_count = 0

    def record_request(self, is_error: bool):
        now_sec = int(time.time())
        self._advance_completed_seconds(now_sec)

        STATE.current_second_count += 1
        if is_error:
            STATE.current_second_error_count += 1

    def maybe_recalculate(self):
        now = time.time()
        interval = self.config["baseline_recalculation_seconds"]
        if now - self.last_recalculation < interval:
            return

        self.last_recalculation = now
        self._advance_completed_seconds(int(now))

        current_hour = self._hour_key_for(int(now))
        min_samples = self.config["minimum_baseline_samples"]
        hourly_samples = list(STATE.hourly_slots[current_hour]["samples"])
        hourly_error_samples = list(STATE.hourly_slots[current_hour]["error_samples"])

        if len(hourly_samples) >= min_samples:
            samples = hourly_samples
            error_samples = hourly_error_samples
            source = f"hourly_slot_{current_hour}"
        else:
            samples = list(STATE.per_second_counts)
            error_samples = list(STATE.per_second_error_counts)
            source = "rolling_30_minute"

        if not samples:
            samples = [self.config["minimum_mean_floor"]]
        if not error_samples:
            error_samples = [0]

        mean = max(statistics.mean(samples), self.config["minimum_mean_floor"])
        stddev = max(statistics.pstdev(samples), self.config["minimum_std_floor"])
        error_mean = max(statistics.mean(error_samples), 0.01)
        error_stddev = max(statistics.pstdev(error_samples), 0.1)

        STATE.effective_mean = round(mean, 4)
        STATE.effective_stddev = round(stddev, 4)
        STATE.effective_error_mean = round(error_mean, 4)
        STATE.effective_error_stddev = round(error_stddev, 4)

        STATE.baseline_history.append({
            "timestamp": int(now),
            "source": source,
            "effective_mean": STATE.effective_mean,
            "effective_stddev": STATE.effective_stddev,
            "effective_error_mean": STATE.effective_error_mean,
        })

        self.audit.write(
            "BASELINE_RECALCULATION",
            "GLOBAL",
            source,
            rate=STATE.effective_mean,
            baseline=f"mean={STATE.effective_mean}, stddev={STATE.effective_stddev}",
            duration="-",
        )
