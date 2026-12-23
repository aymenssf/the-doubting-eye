import json
import uuid
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient
from PIL import Image

from app.api import main
from app.api.monitor import Monitor
from app.vision.data import save
from app.vision.guard import limits, quality
from eval.feedback import identity
from eval.study import conformal, metrics


def test_quality_window():
    m = Monitor()
    good = Image.new("RGB", (96, 256), "#303030")
    config = limits(np.array([quality(good)] * 20))
    assert m.guard(Image.new("RGB", good.size, "white"), config)[1]
    for _ in range(50):
        assert not m.guard(good, config)[1]
    assert "eye_shift_fraction 0.0" in m.render()
    assert "eye_shift_total 1" in m.render()


def test_review_is_append_only(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "STORE", tmp_path)
    c = TestClient(main.app)
    uid = str(uuid.uuid4())
    path = tmp_path / uid / "result.json"
    endpoint = f"/inspections/{uid}/review"
    body = dict(decision="FAIL", note="Visible scratch")
    assert c.post(endpoint, json=body).status_code == 404
    save(path, dict(decision="PASS"))
    assert c.post(endpoint, json=body).status_code == 422
    save(path, dict(decision="REVIEW"))
    assert c.post(endpoint, json={**body, "note": " "}).status_code == 422
    assert c.post(endpoint, json=body).json() == body
    assert c.post(endpoint, json=body).status_code == 409
    assert json.loads(path.read_text())["decision"] == "REVIEW"


def test_pixel_identity():
    im = Image.new("L", (96, 256), 80)
    assert identity(im) == identity(im.convert("RGB"))
    assert identity(im) != identity(im.resize((256, 96)))


def test_confidence_sets_and_budget():
    assert conformal(np.arange(19) / 20) == 0.9
    assert conformal([0.4]) == 1
    assert metrics(
        np.array([1, 1, 0]), np.array([False, False, True]), np.array([False, True, False])
    ) == dict(review=1, miss=1, false_reject=1)


def test_replay_integrity():
    root = Path("console/public")
    data = json.loads((root / "demo.json").read_text())
    batch = data["batch"]
    assert len(batch) == 1004
    assert (
        sum(r["d"] == "REVIEW" for r in data["cases"])
        == sum(r["d"] == "REVIEW" for r in batch)
        == 63
    )
    assert sum(r["d"] == "PASS" and r["y"] for r in batch) == 5
    assert len(data["lab"]) == 90
    assert all((root / f"{k}.webp").exists() for k in data["lab"])
    assert all(
        (root / (c["id"] + suffix + ".webp")).exists()
        for c in data["cases"]
        for suffix in ("", "-mask", "-gt")
    )


def test_candidate_excludes_held_out_and_duplicate_uploads(tmp_path, monkeypatch):
    import torch

    from eval import feedback

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(feedback, "rows", lambda split: [0] if split == "test" else [])
    monkeypatch.setattr(feedback, "load", lambda _: Image.new("RGB", (32, 32), "white"))
    monkeypatch.setattr(feedback, "patches", lambda _: torch.tensor([[[1.0], [2.0]]]))
    for i, color in enumerate(["white", "black", "black"]):
        root = Path(f"artifacts/inspections/{i}")
        save(root / "feedback.json", {"decision": "FAIL"})
        Image.new("RGB", (32, 32), color).save(root / "input.png")
    for split in ("train", "val"):
        np.savez(f"artifacts/{split}-lab.npz", x=np.arange(12).reshape(4, 3), y=[0, 1, 1, 0])
    result = feedback.retrain()
    assert result["eligible"] == 1 and not result["promoted"]
    assert json.loads(Path("artifacts/candidate.json").read_text())["result"] == result


def test_guard_overrides_an_automatic_pass(tmp_path, monkeypatch):
    from time import perf_counter
    from types import SimpleNamespace

    from app.agent.graph import build_graph
    from app.mcp_server.server import local_rules

    monkeypatch.setattr(main, "STORE", tmp_path)
    monkeypatch.setattr(main, "METRICS", Monitor())
    config = limits(np.array([[40.0, 5.0, 4.0]] * 20))
    monkeypatch.setattr(main, "QUALITY", config)
    graph = build_graph(lambda im: np.zeros((im.height, im.width)), "vision")
    monkeypatch.setattr(main, "runtime", lambda: (SimpleNamespace(fingerprint="mock"), graph))
    monkeypatch.setattr(
        main, "read_policy", lambda *_: dict(weights=[0] * 5, bias=-8, threshold=0.1)
    )
    result = main.inspect_image(
        Image.new("RGB", (96, 256), "white"), local_rules(), perf_counter(), 0.0
    )
    assert result["decision"] == "REVIEW" and result["reason"] == "INPUT_SHIFT"
    assert 'eye_inspections_total{decision="REVIEW"} 1' in main.metrics()


def test_published_curves_match_fixed_test():
    data = json.loads(Path("console/public/demo.json").read_text())
    visual = json.loads(Path("reports/visuals.json").read_text())
    rows = data["batch"]
    auto = [r for r in rows if r["d"] != "REVIEW"]
    error = sum((r["d"] == "FAIL") != bool(r["y"]) for r in auto)
    points = visual["curve"]
    assert [len(auto), error] == [941, 16]
    assert [max(r["risk"] for r in auto), len(auto), error] in points
    assert all(
        a[0] < b[0] and a[1] < b[1] and a[2] <= b[2]
        for a, b in zip(points[:-1], points[1:], strict=True)
    )
    assert round(visual["models"]["int8"]["ap"], 3) == 0.953
    assert round(visual["models"]["fp32"]["fps"], 1) == 20.2


def test_guided_cases_match_story():
    data = json.loads(Path("console/public/demo.json").read_text())
    guided = {r["id"]: r for r in data["cases"]}
    assert guided["20121"]["d"] == "FAIL" and guided["20121"]["y"] == 1
    assert guided["20139"]["reason"] == "CONFLICT"
    assert guided["20969"]["d"] == "PASS" and guided["20969"]["y"] == 1
    assert len(guided["20969"]["obs"]) == 1
    assert len(guided) == 72
