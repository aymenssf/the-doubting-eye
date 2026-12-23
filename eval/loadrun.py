import os
import subprocess
import time
from contextlib import contextmanager

import httpx

from eval.live import process


@contextmanager
def services():
    os.environ.update(REGISTERED="1", QUALITY_GUARD="1")
    with (
        process("app.mcp_server.server") as mcp,
        process("uvicorn", "app.api.main:app", "--port", "8000") as api,
    ):
        for _ in range(50):
            if api.poll() is not None or mcp.poll() is not None:
                raise RuntimeError("See artifacts/loopback.log")
            try:
                status = httpx.get("http://127.0.0.1:8000/health", timeout=12).json()
                if status["calibrated"] and status["guard"] and status["version"]:
                    print(status, flush=True)
                    break
            except httpx.ConnectError:
                pass
            time.sleep(0.5)
        else:
            raise RuntimeError("Services unavailable")
        yield


def run():
    with services():
        subprocess.run(
            [
                "artifacts/load-env/bin/locust",
                "-f",
                "eval/loadtest.py",
                "-H",
                "http://127.0.0.1:8000",
                "--headless",
                "-u",
                "4",
                "-r",
                "4",
                "-t",
                "15s",
                "--csv",
                "artifacts/load",
                "--only-summary",
            ],
            check=True,
        )
        print(httpx.get("http://127.0.0.1:8000/metrics").text)


if __name__ == "__main__":
    run()
