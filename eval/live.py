"""Loopback smoke test and end-to-end fixed-policy benchmark, no hosted calls."""

import os
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import httpx
import numpy as np

from app.vision.data import rows, save


@contextmanager
def process(*args):
    with open("artifacts/loopback.log", "a") as log:
        proc = subprocess.Popen(
            [sys.executable, "-m", *args],
            env={**os.environ, "ENGINE": "fp32", "STRATEGY": "fixed"},
            stdout=log,
            stderr=log,
        )
        try:
            yield proc
        finally:
            proc.terminate()
            proc.wait(timeout=10)


def live():
    with (
        process("app.mcp_server.server") as mcp,
        process("uvicorn", "app.api.main:app", "--port", "8000") as api,
        httpx.Client(base_url="http://127.0.0.1:8000", timeout=30) as client,
    ):
        for _ in range(50):
            assert mcp.poll() is None and api.poll() is None
            try:
                status = client.get("/health").raise_for_status().json()
                if status["mcp"] and status["calibrated"] and status["strategy"] == "fixed":
                    break
            except httpx.ConnectError:
                pass
            time.sleep(0.5)
        else:
            raise RuntimeError("Service not ready")
        print(status)
        lat = []
        for i, r in enumerate(rows("val")[:55]):
            body = (Path("data") / r["file"]).read_bytes()
            start = time.perf_counter()
            result = (
                client.post("/inspect", files={"file": ("surface.png", body, "image/png")})
                .raise_for_status()
                .json()
            )
            elapsed = 1000 * (time.perf_counter() - start)
            if i >= 5:
                lat.append(elapsed)
            assert result["reason"] in (None, "RISK_LIMIT", "CONFLICT", "CALIBRATION_CONFLICT"), (
                result
            )
            assert client.get("/inspections/" + result["inspection_id"]).json() == result
            assert client.get(result["evidence"][-1]).headers["content-type"] == "image/png"
        rec = {
            "n": len(lat),
            "mode": "fp32-fixed",
            "p50_ms": float(np.median(lat)),
            "p95_ms": float(np.percentile(lat, 95)),
            "fps": 1000 / float(np.mean(lat)),
        }
        print(rec)
        save("artifacts/live.json", rec)


if __name__ == "__main__":
    live()
