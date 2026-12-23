import argparse
import json
import platform
import resource
import tempfile
import time
from collections import Counter

import numpy as np
import onnxruntime as ort

from app.vision.data import load, rows, save
from app.vision.inference import Predictor
from app.vision.model import tensor


def benchmark(mode, n):
    engine = Predictor(mode)
    inputs = [tensor(load(r))[None] for r in rows("val")[:32]]
    times = []
    for i in range(30 + n):
        t = time.perf_counter()
        engine.session.run(None, {"image": inputs[i % len(inputs)]})
        if i >= 30:
            times.append(time.perf_counter() - t)
    result = dict(
        n=n,
        platform=platform.platform(),
        threads=4,
        ort=ort.__version__,
        fingerprint=engine.fingerprint,
        fps=1 / np.mean(times),
        p50_ms=1000 * np.median(times),
        p95_ms=1000 * np.percentile(times, 95),
        peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        * (1 if platform.system() == "Darwin" else 1024),
    )
    with tempfile.TemporaryDirectory() as d:
        options = ort.SessionOptions()
        options.enable_profiling = True
        options.profile_file_prefix = d + "/ort"
        options.intra_op_num_threads = 4
        sess = ort.InferenceSession(
            f"artifacts/{mode}.onnx", options, providers=["CPUExecutionProvider"]
        )
        sess.run(None, {"image": inputs[0]})
        with open(sess.end_profiling()) as f:
            result["operators"] = dict(
                Counter(
                    ev["args"]["op_name"]
                    for ev in json.load(f)
                    if ev.get("cat") == "Node" and "op_name" in ev["args"]
                )
            )
    print(result)
    save(f"artifacts/bench-{mode}.json", result)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["fp32", "int8"])
    p.add_argument("--n", type=int, default=500)
    args = p.parse_args()
    benchmark(args.mode, args.n)
