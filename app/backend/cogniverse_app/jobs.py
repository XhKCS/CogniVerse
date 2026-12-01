"""Bounded serial job dispatcher.

Each job runs its requested models one after another. A worker exposes a single
in-flight lock, so the dispatcher waits for a busy worker instead of starting a
duplicate GPU request.
"""

from __future__ import annotations

import queue
import threading
from pathlib import Path

from cogniverse.common.latex import analyze_latex

from . import repository
from .config import Settings
from .render import check_renderable
from .workers import WorkerBusy, WorkerError, WorkerPool, WorkerTimeout, WorkerUnavailable


class JobManager:
    def __init__(self, settings: Settings, workers: WorkerPool) -> None:
        self.settings = settings
        self.workers = workers
        self.queue: queue.Queue[str] = queue.Queue(maxsize=settings.queue_max_jobs)
        self._thread: threading.Thread | None = None
        self._stopping = threading.Event()

    # -- lifecycle -----------------------------------------------------
    def start(self, queued_job_ids: list[str]) -> None:
        self._stopping.clear()
        for job_id in queued_job_ids:
            self.submit(job_id)
        self._thread = threading.Thread(target=self._run, name="cogniverse-jobs", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stopping.set()
        if self._thread is not None:
            self._thread.join(timeout=5)

    def submit(self, job_id: str) -> None:
        self.queue.put_nowait(job_id)

    def active_count(self) -> int:
        with repository.reader(self.settings.db_path) as connection:
            return connection.execute(
                "SELECT COUNT(*) FROM jobs WHERE status IN ('queued','running')"
            ).fetchone()[0]

    # -- worker loop ---------------------------------------------------
    def _run(self) -> None:
        while not self._stopping.is_set():
            try:
                job_id = self.queue.get(timeout=0.5)
            except queue.Empty:
                continue
            try:
                self.process(job_id)
            except Exception:  # noqa: BLE001 - a single job must not kill the dispatcher
                repository.set_job_status(self.settings.db_path, job_id, "failed", "INTERNAL_ERROR")
            finally:
                self.queue.task_done()

    def process(self, job_id: str) -> None:
        job = repository.get_job(self.settings.db_path, job_id)
        if job is None or job["status"] not in {"queued", "running"}:
            return
        repository.set_job_status(self.settings.db_path, job_id, "running")
        image = repository.get_image(self.settings.db_path, job["image_id"])
        if image is None:
            repository.set_job_status(self.settings.db_path, job_id, "failed", "INVALID_IMAGE")
            return
        image_path = self.settings.image_dir / image["storage_key"]
        try:
            image_bytes = image_path.read_bytes()
        except OSError:
            repository.set_job_status(self.settings.db_path, job_id, "failed", "INVALID_IMAGE")
            return

        codes: list[str] = []
        for model_id in job["requested_models"]:
            repository.set_prediction_running(self.settings.db_path, job_id, model_id)
            result = self._run_model(model_id, image_bytes)
            repository.set_prediction_result(self.settings.db_path, job_id, model_id, result)
            if result["status"] != "ok":
                codes.append(result.get("error_code") or "INVALID_OUTPUT")

        predictions, _, _ = repository.job_progress(self.settings.db_path, job_id)
        ok_count = sum(1 for row in predictions if row["status"] == "ok")
        if ok_count == len(predictions):
            status, code = "completed", None
        elif ok_count:
            status, code = "partial_failed", codes[0] if codes else None
        else:
            status, code = "failed", codes[0] if codes else "INTERNAL_ERROR"
        repository.set_job_status(self.settings.db_path, job_id, status, code)

    def _run_model(self, model_id: str, image_bytes: bytes) -> dict:
        profile = self.settings.models.get(model_id)
        if profile is None:
            return _failure(model_id, "MODEL_UNAVAILABLE", "该模型未配置")
        client = self.workers.get(model_id)
        try:
            client.wait_ready(timeout_s=self.settings.model_timeout_s)
        except WorkerBusy:
            return _failure(model_id, "MODEL_BUSY", "模型仍在处理上一请求")
        except WorkerError as exc:
            return _failure(model_id, exc.code, str(exc))
        try:
            raw = client.recognize(image_bytes, timeout_s=self.settings.model_timeout_s)
        except WorkerTimeout as exc:
            return _failure(model_id, "TIMEOUT", str(exc))
        except WorkerUnavailable as exc:
            return _failure(model_id, "MODEL_UNAVAILABLE", str(exc))
        except WorkerError as exc:
            return _failure(model_id, exc.code, str(exc))
        except Exception:  # noqa: BLE001 - isolate adapter failures from the API
            return _failure(model_id, "INTERNAL_ERROR", "模型服务内部错误")

        raw_output = str(raw.get("raw_output", ""))
        analysis = analyze_latex(raw_output)
        status = str(raw.get("status", "ok"))
        error_code = raw.get("error_code")
        if status == "ok" and analysis.error:
            status, error_code = "invalid", analysis.error
        latex = analysis.latex
        renderable = (
            check_renderable(latex, node=self.settings.node, project_root=self.settings.project_root)
            if status in {"ok", "invalid"} and latex
            else None
        )
        return {
            "status": status,
            "model_revision": raw.get("model_revision", ""),
            "raw_output": raw_output,
            "latex_pred": latex,
            "latency_ms": raw.get("latency_ms"),
            "error_code": error_code,
            "error_message": raw.get("error_message"),
            "finish_reason": raw.get("finish_reason"),
            "renderable": renderable,
            "generated_tokens": raw.get("generated_tokens"),
        }


def _failure(model_id: str, code: str, message: str) -> dict:
    return {
        "status": "timeout" if code == "TIMEOUT" else "error",
        "model_revision": "",
        "raw_output": "",
        "latex_pred": "",
        "latency_ms": None,
        "error_code": code,
        "error_message": message[:512],
        "finish_reason": None,
        "renderable": None,
        "generated_tokens": None,
    }
