"""Single-model HTTP worker.

The worker runs inside the model's own uv environment and exposes only a fixed
model, loaded from CLI-selected local artifacts. It never accepts a model path,
command or repository URL from an HTTP client.
"""

from __future__ import annotations

import argparse
import base64
import binascii
import io
import json
import logging
import threading
from dataclasses import asdict
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from time import perf_counter

from PIL import Image

from cogniverse.common.latex import analyze_latex
from cogniverse.common.schemas import InferenceOptions
from cogniverse.models.registry import build_recognizer

LOGGER = logging.getLogger("cogniverse.worker")


class ModelState:
    def __init__(self, args: argparse.Namespace) -> None:
        self.args = args
        self.adapter = None
        self.status = "loading"
        self.revision = ""
        self.reason: str | None = None
        self.busy = False
        self.lock = threading.Lock()
        self.loaded_at: str | None = None

    def load(self) -> None:
        try:
            self.adapter, info = build_recognizer(
                self.args.model,
                Path(self.args.config),
                Path(self.args.artifact),
                Path(self.args.adapter) if self.args.adapter else None,
                self.args.device,
            )
            self.adapter.load()
            health = self.adapter.health()
            self.revision = health.model_revision
            self.status = "ready"
            self.loaded_at = datetime.now(UTC).isoformat()
            LOGGER.info("Loaded %s revision=%s", self.args.model, self.revision[:16])
        except Exception as exc:  # noqa: BLE001 - surface load failures in /health
            self.status = "error"
            # /health is user-visible; do not leak local paths or tracebacks.
            self.reason = f"模型加载失败（{type(exc).__name__}）"
            LOGGER.exception("Model load failed")

    def health(self) -> dict:
        return {
            "service": "cogniverse-worker",
            "model_id": self.args.model,
            "model_revision": self.revision,
            "status": self.status,
            "busy": self.busy,
            "device": self.args.device,
            "reason": self.reason,
            "loaded_at": self.loaded_at,
        }

    def recognize(self, image_bytes: bytes, timeout_s: float) -> dict:
        if self.status != "ready" or self.adapter is None:
            raise RuntimeError("MODEL_NOT_READY")
        if not self.lock.acquire(blocking=False):
            raise BusyError
        self.busy = True
        started = perf_counter()
        try:
            image = Image.open(io.BytesIO(image_bytes))
            image.load()
            result = self.adapter.recognize(
                image,
                options=InferenceOptions(self.args.model, "app", timeout_s),
            )
            latency_ms = (perf_counter() - started) * 1000
            analysis = analyze_latex(result.raw_output)
            status, error_code = result.status, result.error_code
            if status == "ok" and analysis.error:
                status, error_code = "invalid", analysis.error
            payload = asdict(result)
            payload.update(
                status=status,
                error_code=error_code,
                latex_pred=analysis.latex,
                latency_ms=latency_ms,
                error_message=None,
            )
            return payload
        finally:
            self.busy = False
            self.lock.release()


class BusyError(RuntimeError):
    pass


def make_handler(state: ModelState, max_bytes: int):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def _json(self, status: int, payload: dict) -> None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:  # noqa: N802 - http.server API
            if self.path == "/health":
                self._json(200, state.health())
            else:
                self._json(404, {"detail": "Not found"})

        def do_POST(self) -> None:  # noqa: N802 - http.server API
            if self.path != "/v1/recognize":
                self._json(404, {"detail": "Not found"})
                return
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > max_bytes:
                self._json(413, {"detail": "请求体过大或为空"})
                return
            if state.status != "ready":
                self._json(503, {"detail": "模型尚未就绪"})
                return
            if state.busy:
                self._json(503, {"detail": "模型忙"})
                return
            try:
                body = json.loads(self.rfile.read(length))
                if body.get("model_id") != state.args.model:
                    self._json(400, {"detail": "模型不匹配"})
                    return
                image_bytes = base64.b64decode(body["image_b64"], validate=True)
                timeout_s = float(body.get("timeout_s", 120))
            except (
                ValueError,
                KeyError,
                TypeError,
                AttributeError,
                UnicodeError,
                binascii.Error,
                json.JSONDecodeError,
            ):
                self._json(400, {"detail": "请求格式无效"})
                return
            try:
                result = state.recognize(image_bytes, timeout_s)
            except BusyError:
                self._json(503, {"detail": "模型忙"})
                return
            except RuntimeError as exc:
                if str(exc) == "MODEL_NOT_READY":
                    self._json(503, {"detail": "模型尚未就绪"})
                else:
                    LOGGER.exception("Recognition failed")
                    self._json(500, {"detail": "模型推理失败"})
                return
            except Exception as exc:  # noqa: BLE001 - isolate one request
                code = "CUDA_OOM" if type(exc).__name__ == "OutOfMemoryError" else "INTERNAL_ERROR"
                LOGGER.exception("Recognition failed")
                self._json(
                    500,
                    {"detail": "模型推理失败", "error_code": code, "error_type": type(exc).__name__},
                )
                return
            self._json(200, result)

        def log_message(self, fmt: str, *args) -> None:
            LOGGER.info("%s - %s", self.address_string(), fmt % args)

    return Handler


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=("bttr", "bttr_seed7", "qwen3vl_zero", "qwen3vl_lora"), required=True)
    parser.add_argument("--config", required=True)
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--adapter")
    parser.add_argument("--device", default="cuda:0")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--max-bytes", type=int, default=16 * 1024 * 1024)
    args = parser.parse_args()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    state = ModelState(args)
    threading.Thread(target=state.load, name="model-load", daemon=True).start()
    server = ThreadingHTTPServer((args.host, args.port), make_handler(state, args.max_bytes))
    server.daemon_threads = True
    LOGGER.info("Worker %s listening on %s:%s", args.model, args.host, args.port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
