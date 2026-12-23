"""Exploratory validation study. Never select thresholds on the official test."""

import json
from pathlib import Path

import numpy as np
import torch
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.preprocessing import StandardScaler
from torch import nn

from app.vision.data import save


def conformal(scores, alpha=0.05):
    k = int(np.ceil((len(scores) + 1) * (1 - alpha)))
    return 1.0 if k > len(scores) else float(np.sort(scores)[k - 1])


def metrics(y, flag, review):
    return dict(
        review=int(review.sum()),
        miss=int((~review & ~flag & (y == 1)).sum()),
        false_reject=int((~review & flag & (y == 0)).sum()),
    )


def train(x, y, seed):
    torch.manual_seed(seed)
    head = nn.Sequential(nn.Linear(x.shape[1], 64), nn.ReLU(), nn.Dropout(0.35), nn.Linear(64, 1))
    opt = torch.optim.AdamW(head.parameters(), lr=0.002)
    for _ in range(25):
        opt.zero_grad()
        loss = nn.functional.binary_cross_entropy_with_logits(
            head(torch.Tensor(x)).flatten(), torch.Tensor(y), pos_weight=torch.tensor(5.0)
        )
        loss.backward()
        opt.step()
    return head.eval()


def active(x, y, v, truth):
    results = []
    for seed in range(5):
        rng = np.random.default_rng(seed)
        idx = rng.permutation(len(y))
        known, pool = idx[:100], idx[100:]
        clf = LogisticRegression(max_iter=500).fit(x[known], y[known])
        p = clf.predict_proba(x[pool])[:, 1]
        committee = np.array(
            [
                train(x[known], y[known], j + seed * 3)(torch.Tensor(x[pool]))
                .detach()
                .sigmoid()
                .numpy()
                .ravel()
                for j in range(3)
            ]
        )
        d = np.full(len(pool), np.inf)
        chosen = []
        for j in known:
            d = np.minimum(d, np.square(x[pool] - x[j]).sum(1))
        for _ in range(100):
            i = int(d.argmax())
            chosen.append(i)
            d = np.minimum(d, np.square(x[pool] - x[pool[i]]).sum(1))

        def score(clf=clf):
            return float(average_precision_score(truth, clf.predict_proba(v)[:, 1]))

        result = {"initial": score()}
        for name, ids in dict(
            random=rng.permutation(len(pool)),
            uncertainty=np.argsort(abs(p - 0.5)),
            disagreement=np.argsort(-committee.std(0)),
            diversity=chosen,
        ).items():
            subset = np.r_[known, pool[ids[:100]]]
            clf.fit(x[subset], y[subset])
            result[name] = score()
        results.append(result)
    return results


def run():
    torch.set_num_threads(3)
    t, c, v = [np.load(f"artifacts/{split}-lab.npz") for split in ("train", "cal", "val")]
    scaler = StandardScaler().fit(t["x"][:, 1:])
    x, val = [scaler.transform(a["x"][:, 1:]) for a in (t, v)]
    truth = v["y"]
    heads = [train(x, t["y"], k) for k in range(5)]
    with torch.no_grad():
        prob = np.stack([m(torch.Tensor(val)).sigmoid().numpy().ravel() for m in heads])
        mc = np.stack(
            [heads[0].train()(torch.Tensor(val)).sigmoid().numpy().ravel() for _ in range(30)]
        )
    fixed = json.loads(Path("artifacts/val/int8-fixed/records.json").read_text())
    review = np.array([r["decision"] == "REVIEW" for r in fixed])
    flag = np.array([r["proposed"] == "FAIL" for r in fixed])
    assert np.allclose([r["observations"][0]["score"] for r in fixed], v["s"])
    n = review.sum()
    results = {"fixed": metrics(truth, flag, review)}

    def compare(name, priority, pred):
        order = np.argsort(-priority, kind="stable")
        results[name] = metrics(truth, pred, np.argsort(order) < n)

    pred = v["s"] >= 0.5
    results["raw"] = metrics(truth, pred, np.zeros_like(pred))
    compare("margin", -abs(v["s"] - 0.5), pred)
    compare("patch distance", v["x"][:, 0], pred)
    compare("ensemble spread", prob.std(0), pred)
    compare("MC dropout", mc.std(0), pred)
    compare("disagreement", abs(prob.mean(0) - v["s"]), pred)

    def features(a):
        return np.c_[a["s"], abs(a["s"] - 0.5), a["x"][:, 0]]

    model = LogisticRegression(max_iter=500).fit(features(c), c["y"] != (c["s"] >= 0.5))
    compare("learned risk", model.predict_proba(features(v))[:, 1], pred)
    q = conformal(np.where(c["y"], 1 - c["s"], c["s"]))
    ok, bad = v["s"] <= q, 1 - v["s"] <= q
    results["conformal"] = metrics(truth, bad, bad == ok)
    router = Path("artifacts/val-qwen.json")
    if router.exists():
        r = json.loads(router.read_text())
        assert [a["file"] for a in r] == [a["file"] for a in fixed]
        compare(
            "Qwen ranking",
            np.array([1.0 if a["error"] else a["uncertainty"] for a in r]),
            np.array([a["proposed"] == "FAIL" for a in r]),
        )
    runs = active(x, t["y"], val, truth)
    out = dict(
        validation=results,
        conformal_q=q,
        set_coverage=float(np.where(truth, bad, ok).mean()),
        active=runs,
        mean_ap={k: float(np.mean([r[k] for r in runs])) for k in runs[0]},
    )
    save("reports/study.json", out)
    print(results, out["mean_ap"])


if __name__ == "__main__":
    run()
