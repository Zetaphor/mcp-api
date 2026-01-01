from __future__ import annotations

import asyncio
import time
from contextlib import AsyncExitStack
from dataclasses import dataclass
from typing import Any

import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamable_http_client

from .config import HttpServerConfig, ServerConfig, StdioServerConfig


@dataclass
class ToolInfo:
    name: str
    description: str | None
    inputSchema: dict[str, Any] | None


class McpServerConnection:
    def __init__(self, name: str, config: ServerConfig) -> None:
        self.name = name
        self.config = config

        # Lock used for connect/close transitions
        self._connect_lock = asyncio.Lock()
        # Lock used to serialize IO on an established session
        self._io_lock = asyncio.Lock()
        self._stack: AsyncExitStack | None = None
        self._session: ClientSession | None = None
        self._last_used_monotonic: float = 0.0
        self._tools_cache: dict[str, ToolInfo] | None = None

    @property
    def last_used_monotonic(self) -> float:
        return self._last_used_monotonic

    def _touch(self) -> None:
        self._last_used_monotonic = time.monotonic()

    async def ensure_connected(self) -> ClientSession:
        async with self._connect_lock:
            if self._session is not None and self._stack is not None:
                self._touch()
                return self._session

            stack = AsyncExitStack()
            try:
                if isinstance(self.config, StdioServerConfig):
                    params = StdioServerParameters(
                        command=self.config.command,
                        args=self.config.args,
                        env=self.config.resolved_env(),
                        cwd=self.config.cwd,
                    )
                    read, write = await stack.enter_async_context(stdio_client(params))
                elif isinstance(self.config, HttpServerConfig):
                    http_client = httpx.AsyncClient(
                        headers=self.config.headers,
                        follow_redirects=True,
                    )
                    await stack.enter_async_context(http_client)
                    read, write, _get_session_id = await stack.enter_async_context(
                        streamable_http_client(self.config.url, http_client=http_client)
                    )
                else:  # pragma: no cover
                    raise TypeError(f"Unsupported server config type: {type(self.config)}")

                session = ClientSession(read, write)
                await stack.enter_async_context(session)
                await session.initialize()

                self._stack = stack
                self._session = session
                self._tools_cache = None
                self._touch()
                return session
            except Exception:
                await stack.aclose()
                raise

    async def close(self) -> None:
        async with self._connect_lock:
            if self._stack is None:
                return
            stack = self._stack
            self._stack = None
            self._session = None
            self._tools_cache = None
        await stack.aclose()

    async def list_tools(self, *, refresh: bool = False) -> list[ToolInfo]:
        async with self._connect_lock:
            if self._tools_cache is not None and not refresh:
                return list(self._tools_cache.values())

        # One reconnect attempt on failure.
        for attempt in range(2):
            session = await self.ensure_connected()
            try:
                async with self._io_lock:
                    tools_result = await session.list_tools()
                break
            except Exception:
                await self.close()
                if attempt == 1:
                    raise
        parsed: dict[str, ToolInfo] = {}
        for t in tools_result.tools:
            parsed[t.name] = ToolInfo(
                name=t.name,
                description=t.description,
                inputSchema=t.inputSchema,
            )

        async with self._connect_lock:
            self._tools_cache = parsed
            self._touch()
            return list(parsed.values())

    async def call_tool(self, tool_name: str, args: dict[str, Any]) -> Any:
        # One reconnect attempt on failure.
        for attempt in range(2):
            session = await self.ensure_connected()
            try:
                # Serialize access to an MCP session; many servers assume a single in-flight request stream.
                async with self._io_lock:
                    result = await session.call_tool(tool_name, args)
                self._touch()
                return result
            except Exception:
                await self.close()
                if attempt == 1:
                    raise
        raise RuntimeError("unreachable")  # pragma: no cover


class McpManager:
    def __init__(self, servers: dict[str, ServerConfig]) -> None:
        self._servers = servers
        self._connections: dict[str, McpServerConnection] = {}
        self._connections_lock = asyncio.Lock()

    @property
    def servers(self) -> dict[str, ServerConfig]:
        return self._servers

    async def get_connection(self, name: str) -> McpServerConnection:
        if name not in self._servers:
            raise KeyError(name)

        async with self._connections_lock:
            existing = self._connections.get(name)
            if existing is not None:
                return existing
            conn = McpServerConnection(name=name, config=self._servers[name])
            self._connections[name] = conn
            return conn

    async def close_all(self) -> None:
        async with self._connections_lock:
            conns = list(self._connections.values())
            self._connections.clear()
        await asyncio.gather(*(c.close() for c in conns), return_exceptions=True)

    async def reap_idle(self, *, idle_seconds: float) -> int:
        """Close any connections idle longer than idle_seconds. Returns count closed."""
        cutoff = time.monotonic() - idle_seconds
        async with self._connections_lock:
            conns = list(self._connections.values())

        to_close: list[McpServerConnection] = [
            c for c in conns if c.last_used_monotonic and c.last_used_monotonic < cutoff
        ]
        if not to_close:
            return 0

        await asyncio.gather(*(c.close() for c in to_close), return_exceptions=True)
        return len(to_close)


