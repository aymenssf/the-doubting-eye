import os
import subprocess

from eval.loadrun import services

if __name__ == "__main__":
    with services():
        subprocess.run(
            ["node", "check.mjs"], cwd="console", env={**os.environ, "LOCAL_EYE": "1"}, check=True
        )
