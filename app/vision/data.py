"""Reproducible KSDD2 manifests. Never deserialize the archive's pickle files."""

import hashlib
import json
import random
import re
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter, ImageOps
from scipy.spatial import cKDTree
from sklearn.model_selection import StratifiedGroupKFold

ROOT = Path("data")
SEED = 42
SIZE = (224, 608)


def digest(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def save(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=2, allow_nan=False))
    tmp.replace(path)


def rows(split):
    return json.loads((ROOT / f"{split}.json").read_text())


def load(row):
    return Image.open(ROOT / row["file"]).convert("RGB")


def mask(row):
    return Image.open(ROOT / row["file"].replace(".png", "_GT.png")).convert("L")


def case_image(case):
    im = load(case)
    if case.get("stress") == "blur":
        im = im.filter(ImageFilter.GaussianBlur(6))
    if case.get("stress") == "dark":
        im = ImageEnhance.Brightness(im).enhance(0.13)
    if case.get("stress") == "occlusion":
        w, h = im.size
        im.paste((100, 100, 100), (0, h // 3, w, 2 * h // 3))
    return im


def split_groups(items):
    def fold(items, n):
        return next(
            StratifiedGroupKFold(n, shuffle=True, random_state=SEED).split(
                items, [r["label"] for r in items], [r["group"] for r in items]
            )
        )

    rest, cal = fold(items, 5)
    remain = [items[i] for i in rest]
    train, val = fold(remain, 5)
    return {
        "train": [remain[i] for i in train],
        "val": [remain[i] for i in val],
        "cal": [items[i] for i in cal],
    }


def prepare():
    archive = ROOT / "KSDD2.zip"
    with zipfile.ZipFile(archive) as z:
        for name in z.namelist():
            if re.fullmatch(r"(test|train)/[0-9]+(_GT)?\.png", name):
                z.extract(name, ROOT)
    items = []
    hashes = []
    for p in sorted(ROOT.glob("*/*.png")):
        if not p.stem.isdigit() or p.parent.name not in ("train", "test"):
            continue
        row = dict(file=str(p.relative_to(ROOT)), sha256=digest(p), group=len(items))
        im = load(row)
        gt = mask(row)
        assert im.size == gt.size
        row["label"] = int(gt.getbbox() is not None)
        thumb = np.array(ImageOps.grayscale(im).resize((17, 16)), dtype=float)
        hashes.append((thumb[:, 1:] > thumb[:, :-1]).flatten())
        items.append(row)
    assert len(items) == 3335 and sum(r["label"] for r in items) == 356
    # Join near duplicates before splitting. Test groups take precedence.
    pairs = cKDTree(hashes).query_pairs(6, p=1)
    first = {}
    for i, r in enumerate(items):
        if r["sha256"] in first:
            pairs.add((first[r["sha256"]], i))
        first[r["sha256"]] = i
    for i, j in sorted(pairs):
        a, b = items[i]["group"], items[j]["group"]
        if a != b:
            for r in items:
                if r["group"] == b:
                    r["group"] = a
    test = [r for r in items if r["file"].startswith("test/")]
    assert len(test) == 1004 and sum(r["label"] for r in test) == 110
    groups = {r["group"] for r in test}
    splits = split_groups(
        [r for r in items if r["file"].startswith("train/") and r["group"] not in groups]
    )
    splits["test"] = test
    for k, v in splits.items():
        print(k, len(v), sum(x["label"] for x in v))
        save(ROOT / f"{k}.json", v)
    rng = random.Random(SEED)
    unique = list({r["group"]: r for r in test}.values())
    cases = []
    for y in (0, 1):
        for i, r in enumerate(rng.sample([r for r in unique if r["label"] == y], 70)):
            cases.append({**r, "stress": None if i < 60 else ["blur", "dark", "occlusion"][i % 3]})
    rng.shuffle(cases)
    save(ROOT / "cases.json", cases)
    save(
        ROOT / "audit.json",
        dict(
            archive=digest(archive),
            near_pairs=sorted(pairs),
            excluded=len(items) - sum(map(len, splits.values())),
        ),
    )
    print("near pairs", len(pairs))


if __name__ == "__main__":
    prepare()
