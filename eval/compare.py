import argparse
import json
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", str(Path("artifacts/mpl").resolve()))
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from app.vision.data import save
from eval.metrics import paired


def compare(split):
    root = Path("artifacts") / split
    base = json.loads((root / "fp32-vision/records.json").read_text())
    fig, ax = plt.subplots(1, 2, figsize=(11, 4), layout="constrained")
    stats = {}
    curves = {}
    for path in sorted(root.glob("*/metrics.json")):
        name = path.parent.name
        data = json.loads(path.read_text())["decisions"]
        records = json.loads((path.parent / "records.json").read_text())
        stats[name] = paired(base, records)
        curve = data["risk_coverage"]
        if not curve:
            continue
        curves[name] = curve
        ax[0].plot(*zip(*curve, strict=False), label=name)
        ax[1].plot(
            *zip(*[r[:2] for r in data["reliability"]], strict=False), marker="o", label=name
        )
    ax[0].set(xlabel="Coverage", ylabel="Error among automated decisions", title="Risk vs coverage")
    ax[1].set(xlabel="Predicted error", ylabel="Observed error", title="Calibration")
    ax[1].plot([0, 1], [0, 1], ":", color="grey")
    for a in ax:
        a.legend()
        a.grid(alpha=0.2)
    fig.savefig(root / "comparison.png", dpi=150)
    if curves:
        coverage = min(c[-1][0] for c in curves.values())
        for name, c in curves.items():
            stats[name]["at_common_coverage"] = min(c, key=lambda p: abs(p[0] - coverage))
            stats[name]["max_coverage_at_5pct_error"] = max(
                (a for a, b in c if b <= 0.05), default=0.0
            )
    save(root / "paired.json", stats)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("split", choices=["val", "test", "cases"])
    compare(p.parse_args().split)
