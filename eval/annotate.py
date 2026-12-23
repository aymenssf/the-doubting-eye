"""Blind, local, resumable annotation. Never load a model or expose source filenames."""

import json
import threading
from html import escape
from pathlib import Path
from typing import Annotated

import uvicorn
from fastapi import Form, HTTPException
from fastapi.responses import RedirectResponse

from app.demo.pages import local_app, page, picture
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


app = local_app()


@app.get("/")
def home():
    photo, status, identifier, *_ = current()
    title = status.strip("*")
    if photo is None:
        return page(title, "<p>Toutes les décisions ont été enregistrées.</p>")
    return page(
        title,
        f"""<section>{picture(photo, "Surface à examiner")}
    <form method="post">
    <input type="hidden" name="identifier" value="{escape(identifier)}">
    <label><input type="radio" name="answer" value="PASS" required> PASS · Aucun défaut visible</label>
    <label><input type="radio" name="answer" value="FAIL"> FAIL · Défaut visible</label>
    <label><input type="radio" name="answer" value="REVIEW"> REVIEW · Visibilité insuffisante</label>
    <label>Pourquoi ?<textarea name="reason" required rows="3" maxlength="1000"></textarea></label>
    <label>Zone concernée (facultatif) <input name="region" maxlength="200"></label>
    <button>Enregistrer et continuer</button></form></section>""",
    )


@app.post("/")
def record(
    identifier: Annotated[str, Form(min_length=1, max_length=64)],
    answer: Annotated[str, Form()],
    reason: Annotated[str, Form(max_length=1000)],
    region: Annotated[str, Form(max_length=200)] = "",
):
    try:
        submit(identifier, answer, reason, region)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return RedirectResponse("/", status_code=303)


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=7861)
