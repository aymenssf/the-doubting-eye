"""Fit an offline candidate on reviewed uploads. Never promote or alter the U-Net."""

import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.preprocessing import StandardScaler

from app.vision.data import load, rows, save
from app.vision.guard import patches


def identity(im):
    return hashlib.sha256(str(im.size).encode() + im.convert("RGB").tobytes()).hexdigest()


def retrain():
    files = sorted(Path("artifacts/inspections").glob("*/feedback.json"))
    if not files:
        return {"eligible": 0}
    seen = {identity(load(r)) for split in ("train", "cal", "val", "test") for r in rows(split)}
    features = []
    labels = []
    for f in files:
        im = Image.open(f.with_name("input.png")).convert("RGB")
        key = identity(im)
        if key in seen:
            continue
        seen.add(key)
        x = patches([im])[0]
        features.append(np.r_[x.mean(0).numpy(), x.amax(0).numpy()])
        labels.append(int(json.loads(f.read_text())["decision"] == "FAIL"))
    if not labels:
        return {"eligible": 0}
    t, v = [np.load(f"artifacts/{s}-lab.npz") for s in ("train", "val")]
    scaler = StandardScaler().fit(t["x"][:, 1:])
    x = scaler.transform(t["x"][:, 1:])
    val = scaler.transform(v["x"][:, 1:])
    clf = LogisticRegression(max_iter=500).fit(x, t["y"])

    def score():
        return float(average_precision_score(v["y"], clf.predict_proba(val)[:, 1]))

    baseline = score()
    clf.fit(np.vstack([x, scaler.transform(features)]), np.r_[t["y"], labels])
    result = dict(eligible=len(labels), baseline_ap=baseline, candidate_ap=score(), promoted=False)
    save(
        "artifacts/candidate.json",
        dict(
            result=result,
            mean=scaler.mean_.tolist(),
            scale=scaler.scale_.tolist(),
            coef=clf.coef_[0].tolist(),
            bias=float(clf.intercept_[0]),
        ),
    )
    return result


if __name__ == "__main__":
    print(retrain())
