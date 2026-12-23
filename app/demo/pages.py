"""Small server-rendered forms for the two local tools."""

from base64 import b64encode
from html import escape
from io import BytesIO

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, PlainTextResponse


def local_app():
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def restrict_browser(request: Request, call_next):
        if request.method == "POST":
            origin = request.headers.get("origin")
            if origin and origin != str(request.base_url).rstrip("/"):
                return PlainTextResponse("Invalid origin", status_code=403)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; img-src data:; style-src 'unsafe-inline'; "
            "form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
        )
        return response

    return app


def picture(content, label):
    if not isinstance(content, bytes):
        buf = BytesIO()
        content.save(buf, "PNG")
        content = buf.getvalue()
    src = b64encode(content).decode("ascii")
    return f'<img alt="{escape(label)}" src="data:image/png;base64,{src}">'


def page(title, body):
    return HTMLResponse(f"""<!doctype html><html lang="fr"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{escape(title)} · The Doubting Eye</title>
    <style>
    body{{font:17px/1.5 system-ui;color:#192122;background:#f3f2ea;max-width:980px;margin:4% auto;padding:16px}}
    section,form{{display:flex;flex-wrap:wrap;align-items:flex-start;gap:18px}}
    form{{flex:1;flex-direction:column;min-width:220px}}
    button,input,textarea{{font:inherit;max-width:100%}}button{{background:#ffb446;border:1px solid;padding:10px;cursor:pointer}}
    img{{max-width:100%;max-height:68vh}}pre{{overflow:auto}}textarea{{display:block}}
    </style><small>THE DOUBTING EYE</small><h1>{escape(title)}</h1>{body}</html>""")
