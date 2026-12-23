import io
import os

os.environ["GRADIO_ANALYTICS_ENABLED"] = "False"
import gradio as gr
import httpx
from PIL import Image


def inspect(im):
    if im is None:
        raise gr.Error("Ajoute une image.")
    buf = io.BytesIO()
    im.save(buf, "PNG")
    url = os.getenv("API_URL", "http://127.0.0.1:8000")
    with httpx.Client(base_url=url, timeout=90) as client:
        r = client.post("/inspect", files={"file": ("surface.png", buf.getvalue(), "image/png")})
        r.raise_for_status()
        result = r.json()
        gallery = [
            Image.open(io.BytesIO(client.get(path).raise_for_status().content)).copy()
            for path in result["evidence"][1:]
        ]
    risk = result["uncertainty"]
    return (
        result["decision"],
        "Non calibrée" if risk is None else f"{risk:.1%}",
        result["report"],
        gallery,
        result,
    )


def build():
    with gr.Blocks(title="The Doubting Eye") as demo:
        gr.Markdown(
            "# The Doubting Eye\nInspection de surface  /  KSDD2  ·  Prototype de recherche"
        )
        with gr.Row():
            with gr.Column(scale=1):
                im = gr.Image(type="pil", label="Surface", height=480)
                button = gr.Button("Inspecter", variant="primary")
            with gr.Column(scale=2):
                with gr.Row():
                    decision = gr.Textbox(label="Décision", interactive=False)
                    risk = gr.Textbox(label="Risque estimé d’erreur", interactive=False)
                report = gr.Textbox(label="Rapport", interactive=False)
                gallery = gr.Gallery(label="Masques et vérifications", columns=3, height=410)
        with gr.Accordion("Journal d’inspection", open=False):
            details = gr.JSON()
        button.click(inspect, im, [decision, risk, report, gallery, details])
    return demo


if __name__ == "__main__":
    build().launch(server_name=os.getenv("DEMO_HOST", "127.0.0.1"), server_port=7860, share=False)
