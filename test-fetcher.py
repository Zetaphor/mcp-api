#!/usr/bin/env python3
"""
Test script for the MCP FastAPI proxy's `fetcher` server (default port 9200).

Examples:
  python test-fetcher.py
  python test-fetcher.py --base-url http://127.0.0.1:9200 --url https://example.com
  python test-fetcher.py --install-browser
  python test-fetcher.py --batch https://example.com https://modelcontextprotocol.io
"""

from __future__ import annotations

import argparse
import json
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def post_json(url: str, payload: dict) -> dict:
    data = json.dumps(payload).encode("utf-8")
    req = Request(url, data=data, headers={"content-type": "application/json"}, method="POST")
    with urlopen(req, timeout=120) as resp:
        body = resp.read().decode("utf-8")
        return json.loads(body) if body else {}


def get_json(url: str) -> dict:
    req = Request(url, headers={"accept": "application/json"}, method="GET")
    with urlopen(req, timeout=30) as resp:
        body = resp.read().decode("utf-8")
        return json.loads(body) if body else {}


def _print_json(obj: object) -> None:
    print(json.dumps(obj, indent=2, ensure_ascii=False))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="http://127.0.0.1:9200")
    ap.add_argument("--server", default="fetcher")

    ap.add_argument("--install-browser", action="store_true", help="Call fetcher.browser_install first")
    ap.add_argument("--with-deps", action="store_true", help="browser_install.withDeps=true")
    ap.add_argument("--force", action="store_true", help="browser_install.force=true")

    ap.add_argument("--url", default="https://example.com", help="URL for fetch_url")
    ap.add_argument("--batch", nargs="*", default=None, help="URLs for fetch_urls (space-separated)")

    ap.add_argument("--timeout-ms", type=int, default=30_000)
    ap.add_argument(
        "--wait-until",
        default="load",
        choices=["load", "domcontentloaded", "networkidle", "commit"],
    )
    ap.add_argument("--extract-content", action="store_true", default=True)
    ap.add_argument("--no-extract-content", action="store_false", dest="extract_content")
    ap.add_argument("--max-length", type=int, default=20_000)
    ap.add_argument("--return-html", action="store_true", default=False)
    ap.add_argument("--wait-for-navigation", action="store_true", default=False)
    ap.add_argument("--navigation-timeout-ms", type=int, default=10_000)
    ap.add_argument("--disable-media", action="store_true", default=True)
    ap.add_argument("--enable-media", action="store_false", dest="disable_media")
    ap.add_argument("--debug", action="store_true", default=False)

    args = ap.parse_args()
    base = args.base_url.rstrip("/")

    try:
        print("== health ==")
        _print_json(get_json(f"{base}/health"))

        print("\n== tools ==")
        _print_json(get_json(f"{base}/servers/{args.server}/tools"))

        if args.install_browser:
            print("\n== call tool: browser_install ==")
            payload = {"withDeps": bool(args.with_deps), "force": bool(args.force)}
            out = post_json(f"{base}/tools/{args.server}/browser_install", payload)
            _print_json(out)

        common_opts = {
            "timeout": args.timeout_ms,
            "waitUntil": args.wait_until,
            "extractContent": bool(args.extract_content),
            "maxLength": args.max_length,
            "returnHtml": bool(args.return_html),
            "waitForNavigation": bool(args.wait_for_navigation),
            "navigationTimeout": args.navigation_timeout_ms,
            "disableMedia": bool(args.disable_media),
            "debug": bool(args.debug),
        }

        if args.batch is not None and len(args.batch) > 0:
            print("\n== call tool: fetch_urls ==")
            payload = {"urls": args.batch, **common_opts}
            out = post_json(f"{base}/tools/{args.server}/fetch_urls", payload)
            _print_json(out)
        else:
            print("\n== call tool: fetch_url ==")
            payload = {"url": args.url, **common_opts}
            out = post_json(f"{base}/tools/{args.server}/fetch_url", payload)
            _print_json(out)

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


