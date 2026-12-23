"""Process-local metrics for one API worker."""

import threading
from collections import Counter, deque

from app.vision.guard import shift


class Monitor:
    def __init__(self):
        self.lock = threading.Lock()
        self.window = deque(maxlen=50)
        self.counts = Counter()
        self.latency = 0.0

    def guard(self, im, config):
        score = shift(im, config)
        alert = score > config["limit"]
        with self.lock:
            self.window.append(alert)
            self.counts["shift"] += alert
        return score, alert

    def observe(self, result):
        with self.lock:
            self.counts[result["decision"]] += 1
            self.latency += result["latency_ms"] / 1000

    def render(self):
        with self.lock:
            lines = [
                f'eye_inspections_total{{decision="{d}"}} {self.counts[d]}'
                for d in ("PASS", "FAIL", "REVIEW")
            ]
            lines.extend(
                [
                    f"eye_shift_total {self.counts['shift']}",
                    f"eye_shift_fraction {sum(self.window) / max(1, len(self.window))}",
                    f"eye_latency_seconds_sum {self.latency}",
                ]
            )
            return "\n".join(lines) + "\n"
