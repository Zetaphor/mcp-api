## MCP API

This is a **FastAPI proxy** that loads a Cursor-style `mcp_settings.json` and exposes each MCP tool as an HTTP endpoint:

- `POST /tools/{server}/{tool:path}` (example: `/tools/gmail/read_email`)

It uses the official MCP Python SDK ([`modelcontextprotocol/python-sdk`](https://github.com/modelcontextprotocol/python-sdk)).

### Requirements

- Python (this project currently targets `>=3.14` per `pyproject.toml`)
- [`uv`](https://github.com/astral-sh/uv)
- Whatever your MCP servers require (e.g. Node.js for `npx`-launched servers)

### Quick start

1) Create `mcp_settings.json` (Cursor-compatible):

```json
{
  "mcpServers": {
    "searxng": {
      "command": "npx",
      "args": ["-y", "mcp-searxng"],
      "env": {
        "SEARXNG_URL": "https://searx.example.com"
      }
    }
  }
}
```

2) (Optional) Create a `.env`:

```bash
MCP_SETTINGS_PATH=./mcp_settings.json
MCP_IDLE_SECONDS=300
MCP_REAP_INTERVAL_SECONDS=30
HOST=127.0.0.1
PORT=8000
```

3) Run:

```bash
uv run mcp-api
```

Or pass host/port explicitly:

```bash
uv run mcp-api --host 0.0.0.0 --port 9000
```

### Endpoints

- `GET /health`: basic status + configured servers
- `GET /servers`: list configured MCP servers
- `GET /servers/{server}/tools?refresh=false`: list tools for a server
- `POST /refresh/{server}`: refresh tool list cache for a server
- `POST /tools/{server}/{tool:path}`: call a tool

### Calling a tool

Example:

```bash
curl -sS -X POST \
  'http://127.0.0.1:8000/tools/searxng/search' \
  -H 'content-type: application/json' \
  -d '{"query":"hello world"}'
```

Response shape:

```json
{
  "server": "searxng",
  "tool": "search",
  "result": {
    "content": [],
    "structuredContent": {},
    "isError": false
  }
}
```

### Remote HTTP MCP servers (optional config)

In addition to stdio-launched servers, this proxy also supports a simple HTTP config shape:

```json
{
  "mcpServers": {
    "my_remote": {
      "url": "http://localhost:8001/mcp",
      "headers": {
        "authorization": "Bearer REPLACE_ME"
      }
    }
  }
}
```

### Notes

- Tool names can include slashes because the route uses `{tool:path}`.
- Servers are started **on-demand** (first call or first `/servers/{server}/tools`) and will be closed after `MCP_IDLE_SECONDS` of inactivity.

