#!/usr/bin/env python3
"""
Test script for the MCP FastAPI proxy on port 9200.

Usage:
  python test_searxng_proxy.py
  python test_searxng_proxy.py --base-url http://127.0.0.1:9200 --query "mcp protocol"
"""

from __future__ import annotations

import argparse
import json
import sys
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError


def post_json(url: str, payload: dict) -> dict:
    data = json.dumps(payload).encode("utf-8")
    req = Request(url, data=data, headers={"content-type": "application/json"}, method="POST")
    with urlopen(req, timeout=60) as resp:
        body = resp.read().decode("utf-8")
        return json.loads(body) if body else {}


def get_json(url: str) -> dict:
    req = Request(url, headers={"accept": "application/json"}, method="GET")
    with urlopen(req, timeout=30) as resp:
        body = resp.read().decode("utf-8")
        return json.loads(body) if body else {}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="http://127.0.0.1:9200")
    ap.add_argument("--server", default="searxng")
    ap.add_argument("--tool", default="searxng_web_search")
    ap.add_argument("--query", default="site:modelcontextprotocol.io Model Context Protocol")
    ap.add_argument("--pageno", type=int, default=1)
    ap.add_argument("--language", default="all")
    ap.add_argument("--safesearch", default="0")
    ap.add_argument("--time-range", dest="time_range", default=None, choices=[None, "day", "month", "year"])
    args = ap.parse_args()

    base = args.base_url.rstrip("/")

    try:
        print("== health ==")
        print(json.dumps(get_json(f"{base}/health"), indent=2))

        print("\n== tools ==")
        tools = get_json(f"{base}/servers/{args.server}/tools")
        print(json.dumps(tools, indent=2))

        print("\n== call tool ==")
        payload = {
            "query": args.query,
            "pageno": args.pageno,
            "language": args.language,
            "safesearch": args.safesearch,
        }
        if args.time_range:
            payload["time_range"] = args.time_range

        out = post_json(f"{base}/tools/{args.server}/{args.tool}", payload)
        print(json.dumps(out, indent=2))
        return 0

    except HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        print(f"HTTP {e.code} {e.reason}\n{body}", file=sys.stderr)
        return 2
    except URLError as e:
        print(f"Connection error: {e}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())