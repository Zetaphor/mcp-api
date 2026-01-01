#!/usr/bin/env python3
"""
Barebones test for the MCP FastAPI proxy (fetcher server) on port 9200.

Hardcoded:
  - base URL: http://127.0.0.1:9200
  - server: fetcher
  - tools: fetch_url, fetch_urls
"""

import json
from urllib.request import Request, urlopen


def post(path: str, payload: dict) -> None:
    url = "http://127.0.0.1:9200" + path
    data = json.dumps(payload).encode("utf-8")
    req = Request(url, data=data, headers={"content-type": "application/json"}, method="POST")
    with urlopen(req, timeout=120) as resp:
        body = resp.read().decode("utf-8")
        print(body)


def main() -> None:
    # Call fetch_url
    post(
        "/tools/fetcher/fetch_url",
        {
            "url": "https://example.com",
            "extractContent": True,
            "maxLength": 4000,
            "returnHtml": False,
            "disableMedia": True,
            "timeout": 30000,
            "waitUntil": "load",
        },
    )

    # # Call fetch_urls
    # post(
    #     "/tools/fetcher/fetch_urls",
    #     {
    #         "urls": [
    #             "https://example.com",
    #             "https://modelcontextprotocol.io",
    #         ],
    #         "extractContent": True,
    #         "maxLength": 2000,
    #         "returnHtml": False,
    #         "disableMedia": True,
    #         "timeout": 30000,
    #         "waitUntil": "load",
    #     },
    # )


if __name__ == "__main__":
    main()


