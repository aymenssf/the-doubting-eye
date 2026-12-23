import asyncio
import json
import os
from typing import Literal

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from pydantic import BaseModel, ConfigDict, Field

from app.mcp_server.server import Rules


async def fetch_rules():
    async with asyncio.timeout(5):
        async with streamablehttp_client(os.getenv("MCP_URL", "http://127.0.0.1:8100/mcp")) as (
            reader,
            writer,
            _,
        ):
            async with ClientSession(reader, writer) as client:
                await client.initialize()
                result = await client.call_tool("get_inspection_rules", {})
                if result.isError:
                    raise ValueError("rule lookup failed")
                return Rules.model_validate(result.structuredContent)


class Choice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["zoom", "flip", "stop"]
    evidence: Literal["no_mask", "localized_mask", "score_changed", "stable_score", "ambiguous"]
    observation: int = Field(ge=0, le=2)


def hosted(observations, allowed):
    # No image bytes, local paths, annotations or client text in this payload.
    prompt = """Choose one allowed action for surface inspection. zoom rechecks the peak at higher scale;
flip tests consistency after horizontal reflection. Prefer checking small or ambiguous findings.
Stop when evidence is sufficient or no checks remain. Explain using the index of the latest
observation (zero based) and an evidence code. no_mask = count zero, localized_mask = count positive,
ambiguous = score in [0.3,0.7], score_changed = difference from initial score >=0.2,
stable_score = difference <0.2 after a recheck. Never issue a verdict."""
    body = dict(
        model=os.environ["LLM_MODEL"],
        temperature=0,
        messages=[
            {"role": "system", "content": prompt},
            {
                "role": "user",
                "content": json.dumps({"observations": observations, "allowed": allowed}),
            },
        ],
        response_format={
            "type": "json_schema",
            "json_schema": {
                "name": "inspection",
                "strict": True,
                "schema": Choice.model_json_schema(),
            },
        },
    )
    url = os.environ["LLM_BASE_URL"].rstrip("/")
    if not url.startswith("https://"):
        raise ValueError("HTTPS required")
    response = httpx.post(
        url + "/chat/completions",
        headers={"Authorization": "Bearer " + os.environ["LLM_API_KEY"]},
        json=body,
        timeout=12,
    )
    response.raise_for_status()
    return Choice.model_validate_json(response.json()["choices"][0]["message"]["content"])


def explain(choice, observations):
    cur = observations[-1]
    delta = abs(cur["score"] - observations[0]["score"])
    checks = {
        "no_mask": (cur["count"] == 0, "Aucune région segmentée"),
        "localized_mask": (cur["count"] > 0, f"{cur['count']} région(s) localisée(s)"),
        "ambiguous": (0.3 <= cur["score"] <= 0.7, "Score intermédiaire"),
        "score_changed": (len(observations) > 1 and delta >= 0.2, "Variation importante du score"),
        "stable_score": (len(observations) > 1 and delta < 0.2, "Score stable après vérification"),
    }
    valid, msg = checks[choice.evidence]
    if choice.observation != len(observations) - 1 or not valid:
        return f"Observation vérifiée par le code · {cur['count']} région(s)"
    return msg
