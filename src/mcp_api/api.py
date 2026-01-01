from __future__ import annotations

import asyncio
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request

from .config import LoadedSettings, load_mcp_settings
from .mcp_manager import McpManager
from .serialization import call_tool_result_to_json


def _load_settings_from_env() -> LoadedSettings:
    settings_path = os.environ.get("MCP_SETTINGS_PATH", "mcp_settings.json")
    return load_mcp_settings(settings_path)


def _idle_seconds() -> float:
    return float(os.environ.get("MCP_IDLE_SECONDS", "300"))


def _reap_interval_seconds() -> float:
    return float(os.environ.get("MCP_REAP_INTERVAL_SECONDS", "30"))


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Prefer .env workflow; harmless if missing.
    load_dotenv()

    loaded = _load_settings_from_env()
    manager = McpManager(loaded.servers)
    app.state.mcp_settings_path = str(Path(loaded.path))
    app.state.mcp_manager = manager

    async def reaper() -> None:
        while True:
            try:
                await manager.reap_idle(idle_seconds=_idle_seconds())
            except Exception:
                # Best-effort cleanup; never kill the API loop.
                pass
            await asyncio.sleep(_reap_interval_seconds())

    reaper_task = asyncio.create_task(reaper())
    try:
        yield
    finally:
        reaper_task.cancel()
        await manager.close_all()


def create_app() -> FastAPI:
    app = FastAPI(title="MCP API", lifespan=lifespan)

    @app.get("/health")
    async def health(request: Request) -> dict[str, Any]:
        manager: McpManager = request.app.state.mcp_manager
        return {
            "ok": True,
            "settings_path": request.app.state.mcp_settings_path,
            "servers": sorted(manager.servers.keys()),
        }

    @app.get("/servers")
    async def list_servers(request: Request) -> dict[str, Any]:
        manager: McpManager = request.app.state.mcp_manager
        servers = []
        for name, cfg in manager.servers.items():
            servers.append({"name": name, "transport": getattr(cfg, "transport", "unknown")})
        return {"servers": servers}

    @app.get("/servers/{server}/tools")
    async def list_tools(server: str, request: Request, refresh: bool = False) -> dict[str, Any]:
        manager: McpManager = request.app.state.mcp_manager
        try:
            conn = await manager.get_connection(server)
        except KeyError:
            raise HTTPException(status_code=404, detail=f"Unknown server '{server}'")
        tools = await conn.list_tools(refresh=refresh)
        return {"server": server, "tools": [t.__dict__ for t in tools]}

    @app.post("/refresh/{server}")
    async def refresh_server(server: str, request: Request) -> dict[str, Any]:
        manager: McpManager = request.app.state.mcp_manager
        try:
            conn = await manager.get_connection(server)
        except KeyError:
            raise HTTPException(status_code=404, detail=f"Unknown server '{server}'")
        tools = await conn.list_tools(refresh=True)
        return {"server": server, "tools": [t.__dict__ for t in tools]}

    # Main proxy route. `tool` uses `:path` so namespacing like gmail/read_email works.
    @app.post("/tools/{server}/{tool:path}")
    async def proxy_tool(
        server: str,
        tool: str,
        request: Request,
    ) -> dict[str, Any]:
        manager: McpManager = request.app.state.mcp_manager
        try:
            conn = await manager.get_connection(server)
        except KeyError:
            raise HTTPException(status_code=404, detail=f"Unknown server '{server}'")

        raw_body = await request.body()
        if not raw_body:
            body: Any = {}
        else:
            try:
                body = await request.json()
            except Exception:
                raise HTTPException(status_code=400, detail="Request body must be valid JSON")

        if body is None:
            body = {}
        if not isinstance(body, dict):
            raise HTTPException(status_code=400, detail="Tool arguments must be a JSON object")

        result = await conn.call_tool(tool, body)
        return {
            "server": server,
            "tool": tool,
            "result": call_tool_result_to_json(result),
        }

    return app


app = create_app()


