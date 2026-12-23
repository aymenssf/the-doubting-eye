"""Frozen offline replay. Rules are pinned to the same YAML as the live MCP tool."""

import argparse
import time
from pathlib import Path

import numpy as np

from app.agent.graph import build_graph, summarize
from app.mcp_server.server import local_rules
from app.vision.calibration import decide, read_policy
from app.vision.data import case_image, mask, rows, save
from app.vision.inference import Predictor
from eval.annotate import key, read
from eval.metrics import VisionMetrics, decision_metrics, human_metrics


def evaluate(mode, strategy, split):
    rules = local_rules()
    engine = Predictor(mode)
    policy = read_policy(engine, strategy, rules)
    if not policy:
        raise RuntimeError("Run calibration for this model and policy first")
    graph = build_graph(engine, strategy)
    metrics = VisionMetrics()
    records = []
    annotations = read()
    cases = rows(split)
    if split == "cases" and any(key(c) not in annotations for c in cases):
        raise ValueError("Finish the 140 blind annotations before scoring them")
    for row in cases:
        im = case_image(row)
        start = time.perf_counter()
        state = graph.invoke({"im": im, "rules": rules})
        r = summarize(state)
        r.update(decide(r, policy))
        r["ms"] = 1000 * (time.perf_counter() - start)
        r.update(row)
        if split == "cases":
            r["human"] = annotations[key(row)]["decision"]
        elif strategy == "vision":
            metrics.add(np.asarray(mask(row)) > 0, state["maps"][0], r["features"][0])
        records.append(r)
        if strategy == "llm" and len(records) == 1 and r["error"] == "LLM_ERROR":
            raise RuntimeError("Check LLM setup")
    dest = Path("artifacts") / split / f"{mode}-{strategy}"
    summary = {
        "policy": policy["identity"],
        "decisions": decision_metrics(records),
        "offline_ms_p50_p95": np.percentile([r["ms"] for r in records], [50, 95]).tolist(),
    }
    if split == "cases":
        for stress in (True, False):
            summary["stress" if stress else "natural"] = human_metrics(
                [r for r in records if bool(r["stress"]) == stress]
            )
    elif strategy == "vision":
        summary["vision"] = metrics.compute()
        summary["always_decide"] = decision_metrics(
            [dict(r, decision=r["proposed"], uncertainty=None) for r in records]
        )
    if mode == "int8":
        transfer = read_policy(Predictor("fp32"), strategy, rules)
        if transfer:
            summary["fp32_policy_on_int8"] = decision_metrics(
                [{**r, **decide(r, transfer)} for r in records]
            )
    save(dest / "records.json", records)
    save(dest / "metrics.json", summary)
    print(dest, {k: v for k, v in summary["decisions"].items() if not isinstance(v, list)})


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["fp32", "int8", "torch"])
    p.add_argument("strategy", choices=["vision", "fixed", "llm"])
    p.add_argument("--split", default="val", choices=["test", "val", "cases"])
    args = p.parse_args()
    evaluate(args.mode, args.strategy, args.split)
