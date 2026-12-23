import json
from pathlib import Path

from locust import HttpUser, task

samples = [
    (Path("data") / r["file"]).read_bytes()
    for r in json.loads(Path("data/val.json").read_text())[:50]
]


class Inspector(HttpUser):
    def on_start(self):
        self.index = 0
        status = self.client.get("/health").json()
        if status["strategy"] != "fixed" or not status["calibrated"]:
            raise RuntimeError("Only run against a calibrated fixed policy")

    @task
    def inspect(self):
        image = samples[self.index % len(samples)]
        self.index += 1
        with self.client.post(
            "/inspect", files={"file": ("part.png", image, "image/png")}, catch_response=True
        ) as response:
            if response.status_code != 200 or response.json()["reason"] not in (
                None,
                "RISK_LIMIT",
                "CALIBRATION_CONFLICT",
                "INPUT_SHIFT",
                "CONFLICT",
            ):
                response.failure("Incomplete inspection")
