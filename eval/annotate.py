"""Blind, local, resumable annotation. Never load a model or expose source filenames."""

import json
import os
import threading
from pathlib import Path

from app.vision.data import case_image, rows, save

FILE = Path("data/annotations.json")
LOCK = threading.Lock()


def read():
    return json.loads(FILE.read_text()) if FILE.exists() else {}


def key(case):
    return case["sha256"]


def current():
    done = read()
    cases = rows("cases")
    for i, c in enumerate(cases, 1):
        if key(c) not in done:
            return case_image(c), f"**Image {i} / {len(cases)}**", key(c), None, "", ""
    return None, "**Terminé · 140 annotations enregistrées**", "", None, "", ""


def submit(identifier, answer, reason, region):
    with LOCK:
        if not identifier:
            return current()
        if answer not in ["PASS", "FAIL", "REVIEW"] or not reason.strip():
            raise ValueError("Choisis un verdict et indique la raison.")
        done = read()
        if identifier in done or identifier not in {key(c) for c in rows("cases")}:
            raise ValueError("Session décalée. Recharge la page.")
        done[identifier] = {"decision": answer, "reason": reason.strip(), "region": region.strip()}
        save(FILE, done)
        return current()


def build():
    os.environ["GRADIO_ANALYTICS_ENABLED"] = "False"
    import gradio as gr

    with gr.Blocks(title="The Doubting Eye · Annotation") as demo:
        gr.Markdown("# The Doubting Eye  /  Revue à l’aveugle")
        with gr.Row():
            photo = gr.Image(label="Surface", interactive=False, height=670)
            with gr.Column():
                status = gr.Markdown()
                gr.Markdown(
                    "**PASS** · Surface lisible sans défaut visible.\n\n**FAIL** · Défaut visible.\n\n**REVIEW** · Qualité ou visibilité insuffisante pour trancher."
                )
                token = gr.State("")
                verdict = gr.Radio(["PASS", "FAIL", "REVIEW"], label="Verdict")
                why = gr.Textbox(label="Pourquoi ?", lines=3)
                region = gr.Textbox(label="Zone concernée (facultatif)")
                submit_btn = gr.Button("Enregistrer et continuer", variant="primary")
        outputs = [photo, status, token, verdict, why, region]
        demo.load(current, outputs=outputs)
        submit_btn.click(submit, [token, verdict, why, region], outputs)
    return demo


if __name__ == "__main__":
    build().launch(server_name="127.0.0.1", server_port=7861, share=False)
