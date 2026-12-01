"""HTTP clients for the isolated BTTR and VLM worker processes."""

from __future__ import annotations

import base64
import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

from .config import ModelProfile


class WorkerError(RuntimeError):
    code = "WORKER_ERROR"


class WorkerUnavailable(WorkerError):
    code = "MODEL_UNAVAILABLE"


class WorkerTimeout(WorkerError):
    code = "TIMEOUT"


class WorkerBusy(WorkerError):
    code = "MODEL_BUSY"


class WorkerInternal(WorkerError):
    code = "INTERNAL_ERROR"


@dataclass
class WorkerHealth:
    model_id: str
    status: str
    model_revision: str = ""
    device: str = ""
    reason: str | None = None
    busy: bool = False

    def as_dict(self) -> dict:
        return {
            "model_id": self.model_id,
            "status": self.status,
            "model_revision": self.model_revision,
            "device": self.device,
            "reason": self.reason,
            "busy": self.busy,
        }


def _request_json(
    url: str, *, data: dict | None = None, timeout: float = 5.0
) -> dict:
    payload = None
    headers = {"Accept": "application/json"}
    if data is not None:
        payload = json.dumps(data).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=payload, headers=headers, method="POST" if data else "GET")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        try:
            body = json.loads(exc.read().decode("utf-8"))
        except Exception:
            body = {}
        if exc.code == 503:
            raise WorkerBusy(body.get("detail", "模型忙")) from exc
        if exc.code >= 500:
            raise WorkerInternal(body.get("detail", "模型服务内部错误")) from exc
        raise WorkerUnavailable(body.get("detail", f"worker HTTP {exc.code}")) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        if isinstance(exc, TimeoutError):
            raise WorkerTimeout("模型响应超时") from exc
        raise WorkerUnavailable("模型服务不可用") from exc


class WorkerClient:
    def __init__(self, profile: ModelProfile) -> None:
        self.profile = profile

    def health(self, timeout: float = 2.0) -> WorkerHealth:
        try:
            data = _request_json(f"{self.profile.worker_url}/health", timeout=timeout)
        except WorkerError:
            return WorkerHealth(self.profile.model_id, "unavailable", reason="模型服务未启动")
        return WorkerHealth(
            model_id=data.get("model_id", self.profile.model_id),
            status=data.get("status", "unavailable"),
            model_revision=data.get("model_revision", ""),
            device=data.get("device", ""),
            reason=data.get("reason"),
            busy=bool(data.get("busy", False)),
        )

    def wait_ready(self, *, timeout_s: float, poll_s: float = 1.0) -> WorkerHealth:
        deadline = time.monotonic() + timeout_s
        health = self.health()
        unavailable_since: float | None = None
        while time.monotonic() < deadline:
            if health.status == "ready" and not health.busy:
                return health
            now = time.monotonic()
            if health.status == "unavailable":
                # A missing worker is not a slow cold start. Give a short grace
                # window for a just-launched process, then fail the model.
                unavailable_since = unavailable_since or now
                if now - unavailable_since >= 5:
                    raise WorkerUnavailable(health.reason or "模型服务不可用")
            else:
                unavailable_since = None
            time.sleep(poll_s)
            health = self.health()
        if health.status == "ready" and health.busy:
            raise WorkerBusy("模型仍在处理上一请求")
        raise WorkerUnavailable(health.reason or "模型尚未就绪")

    def recognize(self, image_bytes: bytes, *, timeout_s: float) -> dict:
        payload = {
            "model_id": self.profile.model_id,
            "image_b64": base64.b64encode(image_bytes).decode("ascii"),
            "timeout_s": timeout_s,
        }
        try:
            return _request_json(
                f"{self.profile.worker_url}/v1/recognize",
                data=payload,
                timeout=timeout_s + 15,
            )
        except WorkerTimeout as exc:
            raise WorkerTimeout("模型推理超时") from exc


class WorkerPool:
    def __init__(self, profiles: dict[str, ModelProfile]) -> None:
        self.clients = {model_id: WorkerClient(profile) for model_id, profile in profiles.items()}

    def get(self, model_id: str) -> WorkerClient:
        return self.clients[model_id]

    def all_health(self) -> dict[str, WorkerHealth]:
        return {model_id: client.health() for model_id, client in self.clients.items()}
