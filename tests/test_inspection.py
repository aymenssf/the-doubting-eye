import io

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.agent.graph import build_graph, summarize
from app.agent.tools import Choice, explain
from app.api import main
from app.mcp_server.server import local_rules
from app.vision.calibration import decide, fit, threshold
from app.vision.inference import observe, recheck
from eval import annotate
from eval.metrics import VisionMetrics, decision_metrics, human_metrics

IM = Image.new("RGB", (80, 120))
RULES = local_rules()


def empty(im):
    return np.zeros((im.height, im.width), np.float32)


def defect(im):
    p = empty(im)
    p[:10, :10] = 0.9
    return p


def graph(predict, reason):
    return build_graph(predict, "llm", reason).invoke({"im": IM, "rules": RULES})


def test_geometry():
    p = defect(IM)
    assert observe(p)["box"] == [0, 0, 10, 10]
    z, roi = recheck(defect, IM, p, "zoom")
    assert roi[:2] == [0, 0] and z.shape == p.shape
    f, _ = recheck(defect, IM, p, "flip")
    assert observe(f)["box"] == [70, 0, 80, 10]
    with pytest.raises(ValueError):
        recheck(defect, IM, p, "run")


def test_budget():
    def reason(obs, allowed):
        return Choice(action=allowed[-1], observation=len(obs) - 1, evidence="no_mask")

    state = graph(empty, reason)
    assert state["used"] == ["flip", "zoom"]
    assert len(state["maps"]) == 3
    assert "Aucune" in state["explanation"]
    bad = graph(empty, lambda *args: Choice(action="zoom", observation=0, evidence="no_mask"))
    assert bad["error"] == "LLM_ERROR" and len(bad["maps"]) == 2


def test_invalid_explanation_and_tool_errors():
    assert "code" in explain(
        Choice(action="stop", observation=0, evidence="no_mask"), [observe(defect(IM))]
    )
    state = graph(empty, lambda *args: Choice(action="invent", observation=0, evidence="no_mask"))
    assert summarize(state)["error"] == "LLM_ERROR"

    def broken(im):
        if im.width < 80:
            raise ValueError()
        return defect(im)

    assert (
        graph(
            broken, lambda *args: Choice(action="zoom", observation=0, evidence="localized_mask")
        )["error"]
        == "RECHECK_ERROR"
    )


def test_hard_refusals():
    r = summarize({"obs": [observe(empty(IM)), observe(defect(IM))], "trace": [], "rules": RULES})
    policy = dict(weights=[0] * 5, bias=0, threshold=1.0)
    assert decide(r, policy)["reason"] == "CONFLICT"
    r["error"] = None
    assert decide(r, None)["decision"] == "REVIEW"
    policy["threshold"] = 0.49
    assert decide(r, policy)["reason"] == "RISK_LIMIT"
    policy["threshold"] = 0.5
    assert decide(r, policy)["reason"] == "CALIBRATION_CONFLICT"
    policy["bias"] = -1
    assert decide(r, policy)["decision"] == "PASS"


def test_calibration():
    y = np.array([True] + [False] * 99)
    t, c, _ = threshold(
        np.array([0.4] + [0.1] * 99), np.zeros(100, bool), y, np.zeros(100, bool), RULES
    )
    assert t == 0.1 and c == 0.99
    records = [
        dict(group=i, label=i % 2, features=[0.1 + 0.8 * (i % 2), 0.4, 0.0, 0.0, 0.0], error=None)
        for i in range(100)
    ]
    p = fit(records, RULES)
    assert p["oof_coverage"] == 1 and p["oof_brier"] < 0.05


def test_metrics():
    metric = VisionMetrics()
    for fn in (defect, empty):
        p = fn(IM)
        metric.add(p > 0.5, p, observe(p)["score"])
    result = metric.compute()
    assert result["map50_95"] == pytest.approx(1) and result["iou"] == 1
    r = [
        dict(
            label=True,
            proposed="PASS",
            decision="REVIEW",
            human="REVIEW",
            observations=[dict(score=0.1)],
            trace=[],
        )
    ]
    assert decision_metrics(r)["automated_accuracy"] is None
    assert decision_metrics(r)["interception"] == 1
    assert human_metrics(r)["review_recall"] == 1


def test_blind(tmp_path, monkeypatch):
    monkeypatch.setattr(annotate, "FILE", tmp_path / "a.json")
    monkeypatch.setattr(annotate, "rows", lambda _: [dict(sha256="key", label=1, file="filename")])
    monkeypatch.setattr(annotate, "case_image", lambda _: IM)
    assert annotate.current()[3] is None
    with pytest.raises(ValueError):
        annotate.submit("key", "FAIL", "", "")
    assert annotate.submit("key", "REVIEW", "blur", "")[0] is None


@pytest.mark.parametrize("offline", [True, False])
def test_api(tmp_path, monkeypatch, offline):
    async def rules():
        if offline:
            raise RuntimeError()
        return RULES

    monkeypatch.setattr(main, "STORE", tmp_path)
    monkeypatch.setattr(main, "fetch_rules", rules)
    monkeypatch.setattr(main, "runtime", lambda: (None, build_graph(defect, "vision")))
    monkeypatch.setattr(main, "read_policy", lambda *_: None)

    class Fake:
        fingerprint = "abc"

    monkeypatch.setattr(main, "runtime", lambda: (Fake(), build_graph(defect, "vision")))
    c = TestClient(main.app)
    assert c.post("/inspect", files={"file": ("a.png", b"bad")}).status_code == 422
    buf = io.BytesIO()
    IM.save(buf, "PNG")
    r = c.post("/inspect", files={"file": ("a.png", buf.getvalue())}).json()
    assert r["decision"] == "REVIEW" and r["reason"] == ("MCP_ERROR" if offline else "UNCALIBRATED")
    assert c.get("/inspections/" + r["inspection_id"]).json() == r
    assert c.get(r["evidence"][-1]).status_code == 200


def test_hosted_receives_only_observations(monkeypatch):
    import json

    import httpx

    from app.agent import tools

    for k, v in {
        "LLM_API_KEY": "fake",
        "LLM_MODEL": "fixture",
        "LLM_BASE_URL": "https://example.test/v1",
    }.items():
        monkeypatch.setenv(k, v)

    def fake(url, **kwargs):
        assert url == "https://example.test/v1/chat/completions"
        body = kwargs["json"]
        msg = json.loads(body["messages"][1]["content"])
        assert set(msg) == {"observations", "allowed"}
        assert set(msg["observations"][0]) == {"score", "area", "box", "count"}
        assert "fake" not in str(body)
        content = json.dumps(dict(action="stop", evidence="no_mask", observation=0))
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"choices": [{"message": {"content": content}}]},
        )

    monkeypatch.setattr(tools.httpx, "post", fake)
    assert graph(empty, tools.hosted)["action"] == "stop"
    monkeypatch.delenv("LLM_API_KEY")
    assert graph(empty, tools.hosted)["error"] == "LLM_ERROR"


def test_blind_form(tmp_path, monkeypatch):
    monkeypatch.setattr(annotate, "FILE", tmp_path / "annotations.json")
    monkeypatch.setattr(
        annotate, "rows", lambda _: [dict(sha256="key", label=1, file="hidden.png")]
    )
    monkeypatch.setattr(annotate, "case_image", lambda _: IM)
    client = TestClient(annotate.app)
    response = client.get("/")
    assert "hidden.png" not in response.text and "data:image/png" in response.text
    data = dict(identifier="key", answer="FAIL", reason="scratch")
    assert client.post("/", data=data, headers={"origin": "https://example.org"}).status_code == 403
    assert "Terminé" in client.post("/", data=data).text
    assert client.post("/", data=data).status_code == 422


def test_demo_form(monkeypatch):
    import httpx

    from app.demo import main as demo

    def serve(request):
        if request.url.path == "/inspect":
            return httpx.Response(
                200,
                json=dict(
                    inspection_id="abc",
                    decision="REVIEW",
                    uncertainty=None,
                    report="<script>test</script>",
                    evidence=["/inspections/abc/input.png"],
                ),
            )
        assert request.url.path == "/inspections/abc/input.png"
        return httpx.Response(200, content=b"png")

    client = TestClient(demo.app)
    original = httpx.Client
    monkeypatch.setattr(
        demo.httpx, "Client", lambda **kw: original(transport=httpx.MockTransport(serve), **kw)
    )
    response = client.post("/", files={"file": ("x.png", b"png")})
    assert response.status_code == 200
    assert "<script>" not in response.text and "data:image/png" in response.text
