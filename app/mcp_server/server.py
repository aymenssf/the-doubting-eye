import os
from pathlib import Path

import yaml
from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, ConfigDict, Field


class Rules(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    version: str
    max_rechecks: int = Field(ge=0, le=2)
    max_escape: float = Field(gt=0, le=0.05)
    max_error: float = Field(gt=0, le=0.05)
    conflict_gap: float = Field(gt=0, le=1)


def local_rules():
    return Rules.model_validate(yaml.safe_load(Path("configs/rules.yaml").read_text()))


server = FastMCP(
    "KSDD2 inspection",
    host=os.getenv("MCP_HOST", "127.0.0.1"),
    port=8100,
    stateless_http=True,
    json_response=True,
)


@server.tool()
def get_inspection_rules() -> Rules:
    """Return read-only limits for the KSDD2 research experiment."""
    return local_rules()


if __name__ == "__main__":
    server.run(transport="streamable-http")
