"""One local, constrained action per image. Qwen only receives detection summaries."""

import time
from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from app.agent.graph import build_graph, summarize
from app.agent.tools import Choice
from app.mcp_server.server import local_rules
from app.vision.calibration import decide, fit
from app.vision.data import digest, load, rows, save
from app.vision.inference import Predictor, observe

PROMPT = """Inspect a metal surface. Choose one action. A = stop for a clear result. B = zoom for a small or ambiguous defect. C = flip to check spatial stability. Return one letter."""


def route(tok, model, observations):
    messages = [
        [
            dict(role="system", content=PROMPT),
            dict(
                role="user",
                content=f"Score {o['score']:.4f}, pixels {o['area']}, regions {o['count']}. Action?",
            ),
        ]
        for o in observations
    ]
    batch = tok(
        [tok.apply_chat_template(m, tokenize=False, add_generation_prompt=True) for m in messages],
        padding=True,
        return_tensors="pt",
    ).to(model.device)
    with torch.inference_mode():
        logits = model(**batch, logits_to_keep=1, use_cache=False).logits[
            :, -1, [tok.convert_tokens_to_ids(a) for a in "ABC"]
        ]
        return logits.float().cpu().numpy()


def run():
    torch.set_num_threads(5)
    root = Path("artifacts/qwen")
    tok = AutoTokenizer.from_pretrained(root, padding_side="left", local_files_only=True)
    model = AutoModelForCausalLM.from_pretrained(
        root, local_files_only=True, dtype=torch.float32
    ).eval()
    engine = Predictor("int8")
    rules = local_rules()

    def choose(obs, allowed):
        return Choice(
            action=action if len(obs) == 1 else "stop",
            observation=len(obs) - 1,
            evidence="localized_mask" if obs[-1]["count"] else "no_mask",
        )

    graph = build_graph(engine, "llm", choose)
    summary = {"model": digest(root / "model.safetensors")}
    policy = None
    for split in ("cal", "val"):
        data = rows(split)
        records = []
        start = time.perf_counter()
        for i in range(0, len(data), 12):
            images = [load(r) for r in data[i : i + 12]]
            maps = [engine(im) for im in images]
            scores = route(tok, model, [observe(p) for p in maps])
            for j, (im, p, score) in enumerate(zip(images, maps, scores, strict=True)):
                action = ["stop", "zoom", "flip"][int(score.argmax())]
                state = graph.invoke(dict(im=im, rules=rules, prob=p))
                r = summarize(state)
                records.append({**data[i + j], **r, "action": action, "logits": score.tolist()})
            if i % 120 == 0:
                print(split, i, time.perf_counter() - start, flush=True)
        elapsed = time.perf_counter() - start
        if split == "cal":
            policy = fit(records, rules)
            save("artifacts/qwen-policy.json", policy)
        for r in records:
            r.update(decide(r, policy))
        save(f"artifacts/{split}-qwen.json", records)
        summary[split] = dict(
            n=len(records),
            seconds=elapsed,
            actions={a: sum(r["action"] == a for r in records) for a in ["stop", "zoom", "flip"]},
            reviews=sum(r["decision"] == "REVIEW" for r in records),
            miss=sum(r["decision"] == "PASS" and r["label"] == 1 for r in records),
            wrong=sum(
                r["decision"] != "REVIEW" and (r["decision"] == "FAIL") != bool(r["label"])
                for r in records
            ),
        )
        print(summary, flush=True)
        save("reports/router.json", summary)


if __name__ == "__main__":
    run()
