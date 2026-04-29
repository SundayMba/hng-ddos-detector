import os
import time
from state import STATE
from utils import parse_nginx_json


class LogMonitor:
    def __init__(self, config, baseline, detector):
        self.log_file = config["log_file"]
        self.baseline = baseline
        self.detector = detector

    def run_forever(self):
        os.makedirs(os.path.dirname(self.log_file), exist_ok=True)
        open(self.log_file, "a").close()

        with open(self.log_file, "r", encoding="utf-8") as f:
            f.seek(0, os.SEEK_END)
            while True:
                line = f.readline()
                if not line:
                    self.baseline.maybe_recalculate()
                    time.sleep(0.2)
                    continue

                event = parse_nginx_json(line)
                if not event:
                    continue

                STATE.total_lines_processed += 1
                is_error = 400 <= event["status"] <= 599
                self.baseline.record_request(is_error)
                self.detector.observe(event)
                self.baseline.maybe_recalculate()
