import json
import os
from html import escape

import httpx
import uvicorn
from fastapi import HTTPException, UploadFile

from app.demo.pages import local_app, page, picture

app = local_app()
FORM = """<form method="post" enctype="multipart/form-data">
<label>Surface PNG ou JPEG, 8 Mo maximum</label>
<input aria-label="Surface" type="file" name="file" accept="image/png,image/jpeg" required>
<button>Inspecter</button></form>"""


@app.get("/")
def home():
    return page("Inspection de surface", FORM)


@app.post("/")
def inspect(file: UploadFile):
    content = file.file.read(8_000_001)
    if len(content) > 8_000_000:
        raise HTTPException(413, "8 Mo maximum")
    url = os.getenv("API_URL", "http://127.0.0.1:8000")
    try:
        with httpx.Client(base_url=url, timeout=90) as client:
            response = client.post("/inspect", files={"file": ("surface.png", content)})
            if response.status_code in (413, 422):
                raise HTTPException(response.status_code, "Image non valide")
            result = response.raise_for_status().json()
            gallery = ""
            for i, name in enumerate(("input.png", "pass-0.png", "pass-1.png", "pass-2.png")):
                path = f"/inspections/{result['inspection_id']}/{name}"
                if path in result["evidence"]:
                    gallery += picture(
                        client.get(path).raise_for_status().content,
                        "Original" if not i else f"Vue {i}",
                    )
    except httpx.HTTPError as error:
        raise HTTPException(502, "Service d’inspection indisponible") from error
    risk = result["uncertainty"]
    estimate = "Non calibré" if risk is None else f"{risk:.1%}"
    log = escape(json.dumps(result, ensure_ascii=False, indent=2))
    return page(
        result["decision"],
        f"""<p>Risque estimé · {estimate}</p>
    <p>{escape(result["report"])}</p><section>{gallery}</section>
    <details><summary>Journal d’inspection</summary><pre>{log}</pre></details><hr>{FORM}""",
    )


if __name__ == "__main__":
    uvicorn.run(app, host=os.getenv("DEMO_HOST", "127.0.0.1"), port=7860)
