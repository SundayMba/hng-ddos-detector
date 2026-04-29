import time
from collections import defaultdict, deque


class RuntimeState:
    def __init__(self):
        self.start_time = time.time()
        self.ip_windows = defaultdict(deque)
        self.global_window = deque()
        self.ip_error_windows = defaultdict(deque)
        self.global_error_window = deque()
        self.per_second_counts = deque(maxlen=60 * 30)
        self.per_second_error_counts = deque(maxlen=60 * 30)
        self.current_second = int(time.time())
        self.current_second_count = 0
        self.current_second_error_count = 0
        self.hourly_slots = defaultdict(lambda: {"samples": deque(maxlen=60 * 30), "error_samples": deque(maxlen=60 * 30)})
        self.effective_mean = 0.2
        self.effective_stddev = 0.5
        self.effective_error_mean = 0.05
        self.effective_error_stddev = 0.2
        self.ip_ban_counts = defaultdict(int)
        self.banned_ips = {}
        self.audit_entries = deque(maxlen=500)
        self.baseline_history = deque(maxlen=720)
        self.total_lines_processed = 0


STATE = RuntimeState()
