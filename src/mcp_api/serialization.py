from __future__ import annotations

from typing import Any

from mcp.types import CallToolResult


def call_tool_result_to_json(result: CallToolResult) -> dict[str, Any]:
    """
    Convert an MCP CallToolResult into stable JSON for HTTP clients.

    Note: The MCP SDK already models this as a pydantic object; we rely on its
    `model_dump(mode="json")` to correctly serialize union content blocks.
    """
    data: dict[str, Any] = result.model_dump(mode="json", by_alias=True, exclude_none=True)
    data.setdefault("content", [])
    data.setdefault("isError", False)
    # structuredContent is optional; keep absent unless present.
    return data


