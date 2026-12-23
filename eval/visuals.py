"""Publish measured curves and benchmark values without local paths or weights."""

import json
from pathlib import Path

from app.vision.data import save


def export():
    models = {}
    for mode in ("fp32", "int8"):
        root = Path("artifacts")
        bench = json.loads((root / f"bench-{mode}.json").read_text())
        metrics = json.loads((root / "test" / f"{mode}-vision/metrics.json").read_text())
        if bench["fingerprint"] != metrics["policy"]["model"]:
            raise ValueError(f"{mode} results refer to different models")
        models[mode] = dict(
            fps=bench["fps"],
            memory=bench["peak_rss_bytes"] / 1e6,
            size=(root / f"{mode}.onnx").stat().st_size / 1e6,
            ap=metrics["vision"]["image_ap"],
            dice=metrics["vision"]["dice"],
        )
    rows = json.loads(Path("artifacts/test/int8-fixed/records.json").read_text())
    eligible = sorted((r for r in rows if not r["error"]), key=lambda r: r["uncertainty"])
    wrong = 0
    curve = []
    for i, r in enumerate(eligible, 1):
        wrong += (r["proposed"] == "FAIL") != bool(r["label"])
        if i == len(eligible) or eligible[i]["uncertainty"] != r["uncertainty"]:
            curve.append([r["uncertainty"], i, wrong])
    save("reports/visuals.json", dict(models=models, curve=curve))


if __name__ == "__main__":
    export()
