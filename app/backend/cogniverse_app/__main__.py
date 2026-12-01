"""Run the local API with uvicorn."""

from __future__ import annotations

import argparse
import logging

import uvicorn

from .config import load_settings
from .main import create_app


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host")
    parser.add_argument("--port", type=int)
    parser.add_argument("--config")
    args = parser.parse_args()
    settings = load_settings(args.config)
    host = args.host or settings.host
    port = args.port or settings.port
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    if host not in {"127.0.0.1", "localhost"}:
        logging.getLogger("cogniverse").warning(
            "Binding %s: this course app is designed for localhost/SSH forwarding only", host
        )
    uvicorn.run(create_app(settings), host=host, port=port, log_level="info", access_log=False)


if __name__ == "__main__":
    main()
