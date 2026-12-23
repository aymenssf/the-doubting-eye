import os

import numpy as np
from scipy.special import expit
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from app.agent.graph import build_graph, summarize
from app.mcp_server.server import local_rules
from app.vision.data import SEED, load, rows, save
from app.vision.inference import Predictor


def threshold(risk, flag, y, blocked, rules):
    best = -1.0
    coverage = 0.0
    curve = []
    for t in np.unique(risk):
        auto = (risk <= t) & ~blocked
        if not auto.any():
            continue
        miss = float((auto & ~flag & y).sum() / y.sum())
        err = float((flag[auto] != y[auto]).mean())
        curve.append([float(auto.mean()), err, miss])
        if miss <= rules.max_escape and err <= rules.max_error:
            best = float(t)
            coverage = float(auto.mean())
    return best, coverage, curve


def fit(records, rules):
    x = np.array([r["features"] for r in records])
    y = np.array([r["label"] for r in records], dtype=bool)
    flag = x[:, 0] >= 0.5
    blocked = np.array([bool(r["error"]) for r in records])
    if any(r["error"] not in (None, "CONFLICT") for r in records):
        raise ValueError("tool failure on calibration set")
    if not y.any() or y.all():
        raise ValueError("both classes required")
    # Estimate P(defect | measured evidence), then P(proposed verdict is wrong).
    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
    prob = np.zeros(len(y))
    groups = [r["group"] for r in records]
    for train, test in StratifiedGroupKFold(5, shuffle=True, random_state=SEED).split(x, y, groups):
        model.fit(x[train], y[train])
        prob[test] = model.predict_proba(x[test])[:, 1]
    risk = np.where(flag, 1 - prob, prob)
    t, c, curve = threshold(risk, flag, y, blocked, rules)
    model.fit(x, y)
    scale, logit = model.steps[0][1], model.steps[1][1]
    weights = logit.coef_[0] / scale.scale_
    return dict(
        weights=weights.tolist(),
        bias=float(logit.intercept_[0] - weights @ scale.mean_),
        threshold=t,
        oof_coverage=c,
        oof_curve=curve,
        oof_brier=float(np.mean((prob - y.astype(float)) ** 2)),
    )


def identity(engine, strategy, rules):
    return dict(
        model=engine.fingerprint,
        strategy=strategy,
        rules=rules.model_dump(),
        llm=[os.getenv("LLM_BASE_URL"), os.getenv("LLM_MODEL")] if strategy == "llm" else None,
    )


def read_policy(engine, strategy, rules):
    path = engine.root / f"{engine.mode}-{strategy}.json"
    if not path.exists():
        return None
    import json

    policy = json.loads(path.read_text())
    return policy if policy["identity"] == identity(engine, strategy, rules) else None


def decide(record, policy):
    reason = record["error"]
    risk = None
    if policy is None:
        reason = reason or "UNCALIBRATED"
    else:
        p = float(expit(np.dot(policy["weights"], record["features"]) + policy["bias"]))
        risk = p if record["proposed"] == "PASS" else 1 - p
        # The aggregate budget can permit a verdict that is individually more
        # likely wrong than right. Never automate a contradicted proposal.
        if 0.5 <= risk <= policy["threshold"]:
            reason = reason or "CALIBRATION_CONFLICT"
        if not np.isfinite(risk) or not 0 <= risk <= policy["threshold"] <= 1:
            reason = reason or "RISK_LIMIT"
    return dict(
        decision="REVIEW" if reason else record["proposed"], reason=reason, uncertainty=risk
    )


def calibrate(mode, strategy):
    engine = Predictor(mode)
    rules = local_rules()
    graph = build_graph(engine, strategy)
    records = []
    for row in rows("cal"):
        record = summarize(graph.invoke({"im": load(row), "rules": rules}))
        if record["error"] not in (None, "CONFLICT"):
            raise RuntimeError(record["trace"][-1])
        records.append({**record, **row})
    policy = fit(records, rules)
    policy["identity"] = identity(engine, strategy, rules)
    save(f"artifacts/{mode}-{strategy}.json", policy)
    print(mode, strategy, policy["threshold"], policy["oof_coverage"])


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["torch", "fp32", "int8"])
    parser.add_argument("strategy", choices=["vision", "fixed", "llm"])
    args = parser.parse_args()
    calibrate(args.mode, args.strategy)
