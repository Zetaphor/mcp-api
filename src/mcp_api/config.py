from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field


class StdioServerConfig(BaseModel):
    """Cursor-style stdio-launched MCP server config."""

    transport: Literal["stdio"] = "stdio"
    command: str
    args: list[str] = Field(default_factory=list)
    env: dict[str, str] = Field(default_factory=dict)
    cwd: str | None = None

    def resolved_env(self) -> dict[str, str]:
        merged: dict[str, str] = dict(os.environ)
        merged.update({k: str(v) for k, v in self.env.items()})
        return merged


class HttpServerConfig(BaseModel):
    """Remote MCP server config (streamable HTTP)."""

    transport: Literal["http"] = "http"
    url: str
    headers: dict[str, str] = Field(default_factory=dict)


ServerConfig = StdioServerConfig | HttpServerConfig


class CursorMcpSettings(BaseModel):
    mcpServers: dict[str, dict[str, Any]] = Field(default_factory=dict)


@dataclass(frozen=True)
class LoadedSettings:
    path: Path
    servers: dict[str, ServerConfig]


def _parse_server_config(name: str, raw: dict[str, Any]) -> ServerConfig:
    # Heuristic:
    # - If it has `url`, treat as HTTP.
    # - Else require `command` for stdio.
    if "url" in raw:
        return HttpServerConfig.model_validate(raw)
    if "command" in raw:
        return StdioServerConfig.model_validate(raw)
    raise ValueError(
        f"Server '{name}' must define either 'command' (stdio) or 'url' (http)."
    )


def load_mcp_settings(path: str | os.PathLike[str]) -> LoadedSettings:
    p = Path(path).expanduser().resolve()
    data = json.loads(p.read_text(encoding="utf-8"))
    settings = CursorMcpSettings.model_validate(data)

    servers: dict[str, ServerConfig] = {}
    for name, raw in settings.mcpServers.items():
        if not isinstance(raw, dict):
            raise ValueError(f"Server '{name}' config must be an object.")
        servers[name] = _parse_server_config(name, raw)

    return LoadedSettings(path=p, servers=servers)


