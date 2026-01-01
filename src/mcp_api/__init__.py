def main() -> None:
    import argparse
    import os

    import uvicorn

    parser = argparse.ArgumentParser(prog="mcp-api")
    parser.add_argument(
        "--host",
        default=os.environ.get("HOST", "127.0.0.1"),
        help="Bind host (or set HOST). Default: 127.0.0.1",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("PORT", "8000")),
        help="Bind port (or set PORT). Default: 8000",
    )
    args = parser.parse_args()

    uvicorn.run("mcp_api.api:app", host=args.host, port=args.port, reload=False)
