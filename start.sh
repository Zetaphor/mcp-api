#!/bin/bash

export MCP_SETTINGS_PATH=./mcp_settings.json
export MCP_IDLE_SECONDS=300
export MCP_REAP_INTERVAL_SECONDS=30
export HOST=0.0.0.0
export PORT=9200

uv run mcp-api