import io
import json
import os
import threading
import uuid
from functools import lru_cache
from pathlib import Path
from time import perf_counter
from typing import Literal

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from app.agent.graph import build_graph, summarize
from app.agent.tools import fetch_rules
from app.api.monitor import Monitor
from app.vision.calibration import decide, read_policy
from app.vision.data import digest, save
from app.vision.inference import Predictor, annotated

STORE = Path("artifacts/inspections")
app = FastAPI(title="The Doubting Eye")
MODE = os.getenv("ENGINE", "int8")
STRATEGY = os.getenv("STRATEGY", "fixed")
METRICS = Monitor()
LOCK = threading.Lock()
QUALITY = (
    json.loads(Path("artifacts/quality.json").read_text())
    if os.getenv("QUALITY_GUARD") == "1"
    else None
)
ACTIVE = (
    json.loads(Path("artifacts/active.json").read_text())
    if os.getenv("REGISTERED") == "1"
    else None
)
if ACTIVE:
    MODE = ACTIVE["engine"]
    STRATEGY = "fixed"


@app.get("/metrics", response_class=PlainTextResponse)
def metrics():
    return METRICS.render()


@app.get("/", include_in_schema=False)
def dashboard():
    path = Path("console/dist/index.html")
    if not path.exists():
        raise HTTPException(404, "Build console first")
    return FileResponse(path)


@lru_cache(maxsize=1)
def runtime():
    if ACTIVE:
        root = Path(ACTIVE["root"])
        if (
            digest(root / f"{MODE}.onnx") != ACTIVE["model"]
            or digest(root / f"{MODE}-fixed.json") != ACTIVE["policy"]
        ):
            raise ValueError("Bundle changed")
        engine = Predictor(MODE, root=root)
    else:
        engine = Predictor(MODE)
    return engine, build_graph(engine, STRATEGY)


@app.get("/health")
async def health():
    status = {
        "engine": MODE,
        "version": ACTIVE["version"] if ACTIVE else None,
        "guard": QUALITY is not None,
        "strategy": STRATEGY,
        "llm_configured": all(os.getenv(k) for k in ("LLM_API_KEY", "LLM_MODEL", "LLM_BASE_URL")),
    }
    try:
        rules = await fetch_rules()
        status["mcp"] = True
    except Exception:
        rules = None
        status["mcp"] = False
    try:
        engine, _ = await run_in_threadpool(runtime)
        status["model"] = True
        status["calibrated"] = (
            rules is not None and read_policy(engine, STRATEGY, rules) is not None
        )
    except Exception:
        status.setdefault("model", False)
        status["calibrated"] = False
    return status


def inspect_image(im, rules, start, rules_ms):
    uid = str(uuid.uuid4())
    dest = STORE / uid
    dest.mkdir(parents=True)
    im.save(dest / "input.png")
    result = dict(
        inspection_id=uid,
        decision="REVIEW",
        uncertainty=None,
        engine=MODE,
        strategy=STRATEGY,
        policy_version=rules.version if rules else None,
        evidence=[f"/inspections/{uid}/input.png"],
        trace=[],
    )
    if rules is None:
        result.update(reason="MCP_ERROR", report="Règles indisponibles. Revue humaine requise.")
    else:
        try:
            engine, graph = runtime()
            policy = read_policy(engine, STRATEGY, rules)
            state = graph.invoke({"im": im, "rules": rules})
            record = summarize(state)
            verdict = decide(record, policy)
            if QUALITY is not None:
                score, alert = METRICS.guard(im, QUALITY)
                result["quality_distance"] = score
                if alert and not verdict["reason"]:
                    verdict.update(decision="REVIEW", reason="INPUT_SHIFT")
            result.update(record, **verdict)
            result["model_sha256"] = engine.fingerprint
            result["report"] = (
                f"{record['explanation'] or 'Inspection visuelle'} · score moyen {record['features'][0]:.3f} · {verdict['decision']}"
            )
            if verdict["reason"]:
                result["report"] += " · " + verdict["reason"]
            for i, p in enumerate(state["maps"]):
                annotated(im, p).save(dest / f"pass-{i}.png")
                result["evidence"].append(f"/inspections/{uid}/pass-{i}.png")
        except Exception as e:
            result.update(
                decision="REVIEW",
                reason="PIPELINE_ERROR",
                uncertainty=None,
                report="Inspection interrompue. Revue humaine requise.",
                error=type(e).__name__,
            )
    result["trace"].insert(
        0, {"tool": "get_inspection_rules", "ms": rules_ms, "ok": rules is not None}
    )
    result["latency_ms"] = 1000 * (perf_counter() - start)
    save(dest / "result.json", result)
    METRICS.observe(result)
    return result


@app.post("/inspect")
async def inspect(file: UploadFile):
    start = perf_counter()
    payload = await file.read(8_000_001)
    if len(payload) > 8_000_000:
        raise HTTPException(413, "8 MB maximum")
    try:
        with Image.open(io.BytesIO(payload), formats=["PNG", "JPEG"]) as image:
            if min(image.size) < 32 or image.width * image.height > 8_000_000:
                raise HTTPException(422, "Invalid dimensions")
            im = image.convert("RGB")
    except (UnidentifiedImageError, ValueError, OSError, Image.DecompressionBombError):
        raise HTTPException(422, "Invalid PNG/JPEG") from None
    lookup = perf_counter()
    try:
        rules = await fetch_rules()
    except Exception:
        rules = None
    return await run_in_threadpool(
        inspect_image, im, rules, start, 1000 * (perf_counter() - lookup)
    )


@app.get("/inspections/{uid}")
def retrieve(uid: uuid.UUID):
    path = STORE / str(uid) / "result.json"
    if not path.exists():
        raise HTTPException(404)
    return json.loads(path.read_text())


@app.get("/inspections/{uid}/{name}")
def evidence(uid: uuid.UUID, name: str):
    path = STORE / str(uid) / name
    if name not in ("input.png", "pass-0.png", "pass-1.png", "pass-2.png") or not path.is_file():
        raise HTTPException(404)
    return FileResponse(path)


class Feedback(BaseModel):
    decision: Literal["PASS", "FAIL"]
    note: str = Field(min_length=1, max_length=500)


@app.post("/inspections/{uid}/review")
def feedback(uid: uuid.UUID, body: Feedback):
    result = retrieve(uid)
    dest = STORE / str(uid) / "feedback.json"
    if result["decision"] != "REVIEW" or not body.note.strip():
        raise HTTPException(422, "Reviewed inspections require a reason and a pending verdict")
    with LOCK:
        if dest.exists():
            raise HTTPException(409, "Already reviewed")
        save(dest, body.model_dump())
    return body
