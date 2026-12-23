"""Metrics with explicit denominators. Undefined rates serialize to null."""

import contextlib
import io

import numpy as np
from pycocotools.coco import COCO
from pycocotools.cocoeval import COCOeval
from sklearn.metrics import average_precision_score, classification_report, confusion_matrix

from app.vision.inference import components


def ratio(num, den):
    return float(num / den) if den else None


def binary(y, flag):
    return dict(
        confusion=confusion_matrix(y, flag, labels=[0, 1]).tolist(),
        per_class=classification_report(
            y,
            flag,
            labels=[0, 1],
            target_names=["normal", "defect"],
            output_dict=True,
            zero_division=0,
        ),
    )


class VisionMetrics:
    def __init__(self):
        self.images = []
        self.annotations = []
        self.results = []
        self.inter = 0
        self.total = 0
        self.y = []
        self.scores = []

    def add(self, gt, p, score):
        i = len(self.images) + 1
        self.images.append(dict(id=i, height=gt.shape[0], width=gt.shape[1]))
        self.y.append(int(gt.any()))
        self.scores.append(score)
        pred = p >= 0.5
        self.inter += int((pred & gt).sum())
        self.total += int(pred.sum() + gt.sum())
        for truth, arr in [(True, gt.astype(float)), (False, p)]:
            for region in components(arr):
                x, y, u, v = region["box"]
                w = u - x
                h = v - y
                box = dict(image_id=i, category_id=1, bbox=[x, y, w, h])
                if truth:
                    self.annotations.append(
                        dict(**box, area=w * h, id=len(self.annotations) + 1, iscrowd=0)
                    )
                else:
                    self.results.append(dict(**box, score=region["confidence"]))

    def compute(self):
        ap = ap50 = 0.0
        if self.results and self.annotations:
            with contextlib.redirect_stdout(io.StringIO()):
                coco = COCO()
                coco.dataset = dict(
                    images=self.images,
                    annotations=self.annotations,
                    categories=[dict(id=1, name="defect")],
                    info={},
                )
                coco.createIndex()
                metric = COCOeval(coco, coco.loadRes(self.results), "bbox")
                metric.evaluate()
                metric.accumulate()
                metric.summarize()
                ap, ap50 = map(float, metric.stats[:2])
        return dict(
            ap50=ap50,
            map50_95=ap,
            dice=ratio(2 * self.inter, self.total),
            iou=ratio(self.inter, self.total - self.inter),
            image_ap=float(average_precision_score(self.y, self.scores)),
            **binary(self.y, (np.array(self.scores) >= 0.5).astype(int)),
        )


def decision_metrics(records):
    y = np.array([r["label"] for r in records], dtype=bool)
    flag = np.array([r["proposed"] == "FAIL" for r in records])
    review = np.array([r["decision"] == "REVIEW" for r in records])
    wrong = flag != y
    auto = ~review
    initial = np.array([r["observations"][0]["score"] >= 0.5 for r in records])
    tools = [t for r in records for t in r["trace"]]
    errors = sum("error" in t for t in tools)
    data = dict(
        n=len(y),
        automated=int(auto.sum()),
        coverage=float(auto.mean()),
        automated_accuracy=ratio((auto & ~wrong).sum(), auto.sum()),
        escaped=int((auto & y & ~flag).sum()),
        defects=int(y.sum()),
        escape_rate=ratio((auto & y & ~flag).sum(), y.sum()),
        interception=ratio((wrong & review).sum(), wrong.sum()),
        unnecessary_refusals=int((~wrong & review).sum()),
        fixed=int(((initial != y) & ~wrong).sum()),
        worsened=int(((initial == y) & wrong).sum()),
        tool_calls=len(tools),
        tool_errors=errors,
        tool_success=ratio(len(tools) - errors, len(tools)),
    )
    if all(r.get("uncertainty") is not None for r in records):
        risk = np.array([r["uncertainty"] for r in records])
        bins = np.minimum((risk * 10).astype(int), 9)
        points = [
            [float(risk[bins == b].mean()), float(wrong[bins == b].mean()), int((bins == b).sum())]
            for b in np.unique(bins)
        ]
        data.update(
            brier=float(((risk - wrong) ** 2).mean()),
            reliability=points,
            ece=sum(abs(a - b) * n for a, b, n in points) / len(y),
        )
        eligible = [i for i, r in enumerate(records) if not r["error"]]
        data["risk_coverage"] = [
            [
                float((risk[eligible] <= t).sum() / len(y)),
                float(wrong[eligible][risk[eligible] <= t].mean()),
            ]
            for t in np.unique(risk[eligible])
        ]
    return data


def human_metrics(records):
    ref = np.array([r["human"] for r in records])
    pred = np.array([r["decision"] for r in records])
    hit = ((ref == "REVIEW") & (pred == "REVIEW")).sum()
    return dict(
        n=len(ref),
        agreement=float((ref == pred).mean()),
        review_precision=ratio(hit, (pred == "REVIEW").sum()),
        review_recall=ratio(hit, (ref == "REVIEW").sum()),
        confusion=confusion_matrix(ref, pred, labels=["PASS", "FAIL", "REVIEW"]).tolist(),
    )


def paired(a, b):
    if [r["sha256"] for r in a] != [r["sha256"] for r in b]:
        raise ValueError("unpaired runs")
    rng = np.random.default_rng(42)
    groups = np.array([r["group"] for r in a])
    keys, idx = np.unique(groups, return_inverse=True)
    weights = rng.multinomial(len(keys), np.ones(len(keys)) / len(keys), size=2000)[:, idx]

    def stats(r):
        auto = np.array([x["decision"] != "REVIEW" for x in r])
        y = np.array([bool(x["label"]) for x in r])
        fail = np.array([x["decision"] == "FAIL" for x in r])
        return [
            (weights @ auto) / weights.sum(1),
            (weights @ (auto & y & ~fail)) / np.maximum(1, weights @ y),
        ]

    return {
        k: np.percentile(v - u, [2.5, 50, 97.5]).tolist()
        for k, u, v in zip(["delta_coverage", "delta_escape"], stats(a), stats(b), strict=False)
    }
