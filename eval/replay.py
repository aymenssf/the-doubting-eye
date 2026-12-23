"""Static demo, no camera or hosted model needed."""

import io
import json
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter
from scipy.ndimage import uniform_filter1d
from sklearn.metrics import average_precision_score

from app.agent.graph import build_graph, summarize
from app.mcp_server.server import local_rules
from app.vision.calibration import decide, read_policy
from app.vision.data import digest, load, mask, rows, save
from app.vision.guard import limits, shift
from app.vision.inference import Predictor, annotated


def distort(im, kind, t):
    if not t:
        return im
    if kind == "Focus":
        return im.filter(ImageFilter.GaussianBlur(6 * t))
    if kind == "Motion":
        return Image.fromarray(uniform_filter1d(np.asarray(im), int(31 * t), axis=1))
    if kind == "Lighting":
        return ImageEnhance.Brightness(im).enhance(1 - 0.87 * t)
    if kind == "Noise":
        return Image.fromarray(
            np.clip(
                np.asarray(im) + np.random.default_rng(42).normal(0, 35 * t, (*im.size[::-1], 1)),
                0,
                255,
            ).astype("uint8")
        )
    if kind == "Angle":
        return im.rotate(12 * t, resample=Image.Resampling.BILINEAR)
    if kind == "JPEG":
        f = io.BytesIO()
        im.save(f, format="JPEG", quality=int(95 - 92 * t))
        return Image.open(f).convert("RGB")
    raise ValueError(kind)


def run():
    model = Predictor("int8")
    graph = build_graph(model, "fixed")
    rules = local_rules()
    policy = read_policy(model, "fixed", rules)
    assert policy
    config = limits(np.load("artifacts/cal-lab.npz")["q"])
    save("artifacts/quality.json", config)

    def inspect(im):
        state = graph.invoke(dict(im=im, rules=rules))
        r = summarize(state)
        return {**r, **decide(r, policy), "shift": shift(im, config)}, state["maps"]

    root = Path("console/public")
    root.mkdir(exist_ok=True)
    records = json.loads(Path("artifacts/test/int8-fixed/records.json").read_text())

    def compact(r):
        return dict(
            id=Path(r["file"]).stem,
            y=r["label"],
            d=r["decision"],
            s=r["observations"][0]["score"],
            risk=r["uncertainty"],
            reason=r["reason"],
        )

    cases = []
    for r in sorted(
        records,
        key=lambda r: (
            ["20121", "20969", "20000"].index(Path(r["file"]).stem)
            if Path(r["file"]).stem in ["20121", "20969", "20000"]
            else 3
        ),
    ):
        case = compact(r)
        if case["d"] != "REVIEW" and len(cases) >= 10:
            continue
        im = load(r)
        out, maps = inspect(im)
        assert out["decision"] == case["d"]
        stem = case["id"]
        im.save(root / f"{stem}.webp", quality=95)
        annotated(im, maps[0]).save(root / f"{stem}-mask.webp", quality=92)
        Image.composite(Image.new("RGB", im.size, "#53e1ff"), im, mask(r)).save(
            root / f"{stem}-gt.webp", quality=92
        )
        if len(maps) > 1:
            annotated(im, maps[1]).save(root / f"{stem}-zoom.webp", quality=92)
        cases.append({**case, "obs": out["observations"], "trace": out["trace"]})
    lab = {}
    for c in cases[:3]:
        im = load({"file": f"test/{c['id']}.png"})
        for kind in ["Focus", "Motion", "Lighting", "Noise", "Angle", "JPEG"]:
            for level in range(5):
                key = f"{c['id']}-{kind}-{level}"
                changed = distort(im, kind, level / 4)
                out, maps = inspect(changed)
                annotated(changed, maps[0]).save(root / f"{key}.webp", quality=87)
                lab[key] = dict(
                    score=out["observations"][0]["score"], d=out["decision"], shift=out["shift"]
                )
    save(
        root / "demo.json",
        dict(cases=cases, lab=lab, limit=config["limit"], batch=list(map(compact, records))),
    )
    print(len(cases), flush=True)
    stress = {}
    val = rows("val")
    sample = []
    for y in (0, 1):
        sample.extend([r for r in val if r["label"] == y][:40])
    for kind in ["Clean", "Focus", "Motion", "Lighting", "Noise", "Angle", "JPEG", "KSDD1"]:

        def images(kind):
            if kind != "KSDD1":
                for r in sample:
                    yield distort(load(r), kind, 0 if kind == "Clean" else 1), r["label"]
            else:
                assert (
                    digest("data/KSDD1.zip")
                    == "65dc621693418585de9c4467d1340ea7958a6181816f0dc2883a1e8b61f9d4dc"
                )
                with zipfile.ZipFile("data/KSDD1.zip") as z:
                    for name in sorted(z.namelist()):
                        if name.endswith(".jpg"):
                            m = Image.open(io.BytesIO(z.read(name[:-4] + "_label.bmp")))
                            yield (
                                Image.open(io.BytesIO(z.read(name))).convert("RGB"),
                                int(m.convert("L").getbbox() is not None),
                            )

        results = [(inspect(im)[0], y) for im, y in images(kind)]
        stress[kind] = dict(
            n=len(results),
            positive=sum(y for r, y in results),
            ap=float(
                average_precision_score(
                    [y for r, y in results], [r["observations"][0]["score"] for r, y in results]
                )
            ),
            miss=sum(r["decision"] == "PASS" and y == 1 for r, y in results),
            review=sum(r["decision"] == "REVIEW" for r, y in results),
            false_reject=sum(r["decision"] == "FAIL" and y == 0 for r, y in results),
            shift=sum(r["shift"] > config["limit"] for r, y in results),
            guarded_miss=sum(
                r["decision"] == "PASS" and y == 1 and r["shift"] <= config["limit"]
                for r, y in results
            ),
            guarded_review=sum(
                r["decision"] == "REVIEW" or r["shift"] > config["limit"] for r, y in results
            ),
        )
        print(kind, stress[kind], flush=True)
        save("reports/stress.json", stress)


if __name__ == "__main__":
    run()
