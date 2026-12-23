"""Bounded evidence collection. No language model output can set a verdict."""

from time import perf_counter
from typing import TypedDict

import numpy as np
from langgraph.graph import END, START, StateGraph

from app.agent.tools import explain, hosted
from app.vision.inference import observe, recheck


class State(TypedDict, total=False):
    im: object
    prob: object
    maps: list
    obs: list
    trace: list
    used: list
    action: str
    error: str
    explanation: str
    rules: object


def build_graph(predict, strategy, reason=hosted):
    if strategy not in ("vision", "fixed", "llm"):
        raise ValueError(strategy)

    def detect(s):
        start = perf_counter()
        p = s["prob"] if "prob" in s else predict(s["im"])
        return dict(
            maps=[p],
            obs=[observe(p)],
            used=[],
            trace=[{"tool": "detect", "ms": 1000 * (perf_counter() - start)}],
        )

    def plan(s):
        used = s["used"]
        allowed = ["stop"]
        if len(used) < s["rules"].max_rechecks:
            allowed.extend(a for a in ("zoom", "flip") if a not in used)
        if strategy == "vision":
            return {"action": "stop"}
        if strategy == "fixed":
            return {
                "action": "zoom" if "zoom" in allowed and s["obs"][0]["score"] >= 0.1 else "stop"
            }
        start = perf_counter()
        try:
            choice = reason(s["obs"], allowed)
            if choice.action not in allowed:
                raise ValueError("budget")
            msg = explain(choice, s["obs"])
            trace = {"tool": "reason", "ms": 1000 * (perf_counter() - start), **choice.model_dump()}
            return dict(action=choice.action, explanation=msg, trace=s["trace"] + [trace])
        except Exception as e:
            return dict(
                action="stop",
                error="LLM_ERROR",
                trace=s["trace"] + [{"tool": "reason", "error": type(e).__name__}],
            )

    def check(s):
        start = perf_counter()
        try:
            action = s["action"]
            p, box = recheck(predict, s["im"], s["maps"][0], action)
            trace = {"tool": action, "roi": box, "ms": 1000 * (perf_counter() - start)}
            return dict(
                maps=s["maps"] + [p],
                obs=s["obs"] + [observe(p)],
                used=s["used"] + [action],
                trace=s["trace"] + [trace],
            )
        except Exception as e:
            return dict(
                error="RECHECK_ERROR",
                trace=s["trace"] + [{"tool": s["action"], "error": type(e).__name__}],
            )

    graph = StateGraph(State)
    for name, node in [("detect", detect), ("plan", plan), ("check", check)]:
        graph.add_node(name, node)
    graph.add_edge(START, "detect")
    graph.add_edge("detect", "plan")
    graph.add_conditional_edges("plan", lambda s: END if s["action"] == "stop" else "check")
    graph.add_conditional_edges("check", lambda s: END if s.get("error") else "plan")
    return graph.compile()


def summarize(state):
    obs = state["obs"]
    scores = [x["score"] for x in obs]
    avg = float(np.mean(scores))
    gap = max(scores) - min(scores)
    first = obs[0]
    features = [avg, abs(avg - 0.5), float(np.log1p(first["area"])), gap, float(len(scores) - 1)]
    error = state.get("error")
    if not error and min(scores) < 0.5 <= max(scores) and gap >= state["rules"].conflict_gap:
        error = "CONFLICT"
    return dict(
        observations=obs,
        features=features,
        proposed="FAIL" if avg >= 0.5 else "PASS",
        error=error,
        trace=state["trace"],
        explanation=state.get("explanation", ""),
    )
