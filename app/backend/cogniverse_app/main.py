"""FastAPI application for the local CogniVerse workbench."""

from __future__ import annotations

import json
import logging
import queue
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from cogniverse.common.latex import analyze_latex

from . import e3_review, experiments, photo_test, repository
from .config import Settings, load_settings
from .db import init_db
from .export import export_markdown, export_tex
from .jobs import JobManager
from .render import check_renderable
from .schemas import (
    E3ReviewUpdate,
    NoteCreate,
    NoteItemCreate,
    NoteItemPatch,
    NoteUpdate,
    PhotoExportRequest,
    PhotoSampleUpdate,
    RecognitionRequest,
)
from .storage import ImageRejected, decode_upload, safe_image_path, store_image
from .workers import WorkerPool

LOGGER = logging.getLogger("cogniverse.app")
UNSAFE_EDIT_CODES = {"UNSAFE_MACRO", "INVALID_FORMAT", "OUTPUT_TOO_LONG"}


def _validate_edit(latex: str) -> str:
    analysis = analyze_latex(latex)
    if analysis.error in UNSAFE_EDIT_CODES:
        raise HTTPException(status_code=422, detail=f"LaTeX 校验失败：{analysis.error}")
    value = latex.strip()
    if not value:
        raise HTTPException(status_code=422, detail="LaTeX 内容不能为空")
    return value


def create_app(
    settings: Settings | None = None,
    *,
    workers: WorkerPool | None = None,
    start_dispatcher: bool = True,
) -> FastAPI:
    settings = settings or load_settings()
    workers = workers or WorkerPool(settings.models)
    manager = JobManager(settings, workers)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        settings.storage_dir.mkdir(parents=True, exist_ok=True)
        settings.image_dir.mkdir(parents=True, exist_ok=True)
        init_db(settings.db_path)
        try:
            photo_test.seed_formulas(settings.db_path, settings.photo_formulas_path)
        except Exception:  # noqa: BLE001 - keep notes/recognition usable if the catalogue is bad
            LOGGER.exception("Could not seed photo_test formulas")
        queued = repository.recover_jobs(settings.db_path)
        if start_dispatcher:
            manager.start(queued)
        app.state.settings = settings
        app.state.workers = workers
        app.state.manager = manager
        try:
            yield
        finally:
            if start_dispatcher:
                manager.stop()

    app = FastAPI(
        title="CogniVerse",
        version="0.1.0",
        description="Handwritten formula recognition with BTTR and Qwen3-VL.",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Content-Type"],
        allow_credentials=False,
    )

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception):
        LOGGER.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(status_code=500, content={"detail": "INTERNAL_ERROR"})

    # -- health and models --------------------------------------------
    @app.get("/api/v1/health")
    def health():
        health_map = workers.all_health()
        return {
            "service": "cogniverse",
            "version": "0.1.0",
            "status": "ok",
            "queue_active": manager.active_count(),
            "models": {model_id: value.as_dict() for model_id, value in health_map.items()},
        }

    @app.get("/api/v1/models")
    def models():
        health_map = workers.all_health()
        result = []
        for model_id, profile in settings.models.items():
            health = health_map[model_id]
            reason = health.reason
            if health.status == "loading":
                reason = "模型加载中"
            elif health.status == "unavailable":
                reason = reason or "模型服务未启动"
            result.append(
                {
                    "id": model_id,
                    "label": profile.label,
                    "description": profile.description,
                    "status": health.status,
                    "reason": reason,
                    "revision": health.model_revision,
                    "device": health.device,
                    "busy": health.busy,
                }
            )
        return {"models": result}

    # -- images -------------------------------------------------------
    @app.post("/api/v1/images", status_code=201)
    async def upload_image(file: UploadFile = File(...)):
        data = await file.read(settings.upload_max_bytes + 1)
        await file.close()
        try:
            image = decode_upload(
                data,
                max_bytes=settings.upload_max_bytes,
                max_pixels=settings.image_max_pixels,
            )
            stored = store_image(image, settings.image_dir)
        except ImageRejected as exc:
            status = 413 if exc.code == "FILE_TOO_LARGE" else 415 if exc.code == "UNSUPPORTED_FORMAT" else 422
            raise HTTPException(status_code=status, detail=exc.message) from exc
        record = repository.insert_image(
            settings.db_path,
            image_id=stored.image_id,
            storage_key=stored.storage_key,
            sha256=stored.sha256,
            mime=stored.mime,
            width=stored.width,
            height=stored.height,
        )
        return _public_image(record)

    @app.get("/api/v1/images/{image_id}")
    def get_image(image_id: str):
        record = repository.get_image(settings.db_path, image_id)
        if record is None:
            raise HTTPException(status_code=404, detail="图片不存在")
        try:
            path = safe_image_path(settings.image_dir, record["storage_key"])
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail="图片文件不存在") from exc
        return FileResponse(path, media_type=record["mime"], filename=None)

    @app.delete("/api/v1/images/{image_id}")
    def delete_image(image_id: str):
        record = repository.get_image(settings.db_path, image_id)
        if record is None:
            raise HTTPException(status_code=404, detail="图片不存在")
        refs = repository.image_references(settings.db_path, image_id)
        if refs["jobs"] or refs["note_items"] or refs["notes"] or refs["photo_samples"]:
            raise HTTPException(status_code=409, detail="图片已被识别任务、笔记或实拍标注引用，不能删除")
        repository.delete_image(settings.db_path, image_id)
        try:
            safe_image_path(settings.image_dir, record["storage_key"]).unlink()
        except FileNotFoundError:
            pass
        return {"deleted": image_id}

    # -- recognition jobs --------------------------------------------
    @app.post("/api/v1/recognitions", status_code=202)
    def create_recognition(body: RecognitionRequest):
        unknown = [model for model in body.models if model not in settings.models]
        if unknown:
            raise HTTPException(status_code=422, detail=f"未知模型：{', '.join(unknown)}")
        if repository.get_image(settings.db_path, body.image_id) is None:
            raise HTTPException(status_code=404, detail="图片不存在")
        health_map = workers.all_health()
        ready = [model for model in body.models if health_map[model].status == "ready"]
        if not ready:
            raise HTTPException(status_code=503, detail="所选模型均未就绪")
        if manager.active_count() >= settings.queue_max_jobs:
            raise HTTPException(status_code=429, detail="识别队列已满，请稍后重试")
        try:
            job = repository.create_job(settings.db_path, image_id=body.image_id, models=body.models)
            manager.submit(job["id"])
        except queue.Full as exc:
            raise HTTPException(status_code=429, detail="识别队列已满，请稍后重试") from exc
        return job

    @app.get("/api/v1/recognitions")
    def list_recognitions(limit: int = Query(default=20, ge=1, le=100)):
        return {"jobs": repository.list_jobs(settings.db_path, limit=limit)}

    @app.get("/api/v1/recognitions/{job_id}")
    def get_recognition(job_id: str):
        job = repository.get_job(settings.db_path, job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="识别任务不存在")
        return job

    # -- notes --------------------------------------------------------
    @app.get("/api/v1/notes")
    def list_notes(q: str | None = Query(default=None, max_length=120)):
        return {"notes": repository.list_notes(settings.db_path, query=q)}

    @app.post("/api/v1/notes", status_code=201)
    def create_note(body: NoteCreate):
        return repository.create_note(settings.db_path, body.name, body.content_md)

    @app.get("/api/v1/notes/{note_id}")
    def get_note(note_id: str):
        note = repository.get_note(settings.db_path, note_id)
        if note is None:
            raise HTTPException(status_code=404, detail="笔记不存在")
        return note

    @app.patch("/api/v1/notes/{note_id}")
    def update_note(note_id: str, body: NoteUpdate):
        note = repository.update_note(
            settings.db_path, note_id, name=body.name, content_md=body.content_md
        )
        if note is None:
            raise HTTPException(status_code=404, detail="笔记不存在")
        return note

    @app.delete("/api/v1/notes/{note_id}")
    def delete_note(note_id: str):
        if not repository.delete_note(settings.db_path, note_id):
            raise HTTPException(status_code=404, detail="笔记不存在")
        return {"deleted": note_id}

    @app.post("/api/v1/notes/{note_id}/items", status_code=201)
    def add_note_item(note_id: str, body: NoteItemCreate):
        if repository.get_note(settings.db_path, note_id) is None:
            raise HTTPException(status_code=404, detail="笔记不存在")
        latex = _validate_edit(body.edited_latex)
        prediction_id = None
        if body.source == "model":
            if not body.job_id or not body.model_id:
                raise HTTPException(status_code=422, detail="模型结果必须指定 job_id 和 model_id")
            prediction = repository.get_prediction(settings.db_path, body.job_id, body.model_id)
            if prediction is None:
                raise HTTPException(status_code=404, detail="识别结果不存在")
            if prediction["status"] not in {"ok", "invalid"}:
                raise HTTPException(status_code=409, detail="该模型结果不可用")
            prediction_id = prediction["id"]
        note = repository.add_note_item(
            settings.db_path,
            note_id,
            prediction_id=prediction_id,
            source=body.source,
            edited_latex=latex,
        )
        return note

    @app.patch("/api/v1/notes/{note_id}/items/{item_id}")
    def patch_note_item(note_id: str, item_id: str, body: NoteItemPatch):
        latex = _validate_edit(body.edited_latex) if body.edited_latex is not None else None
        note = repository.update_note_item(
            settings.db_path, note_id, item_id, edited_latex=latex, sort_order=body.sort_order
        )
        if note is None:
            raise HTTPException(status_code=404, detail="笔记条目不存在")
        return note

    @app.delete("/api/v1/notes/{note_id}/items/{item_id}")
    def delete_note_item(note_id: str, item_id: str):
        if not repository.delete_note_item(settings.db_path, note_id, item_id):
            raise HTTPException(status_code=404, detail="笔记条目不存在")
        return {"deleted": item_id}

    @app.get("/api/v1/notes/{note_id}/export")
    def export_note(note_id: str, format: str = Query(default="md", pattern="^(md|tex)$")):
        note = repository.get_note(settings.db_path, note_id)
        if note is None:
            raise HTTPException(status_code=404, detail="笔记不存在")
        if not (note.get("content_md") or "").strip() and not note["items"]:
            raise HTTPException(status_code=409, detail="笔记为空，无法导出")
        if format == "md":
            content, media = export_markdown(note), "text/markdown; charset=utf-8"
        else:
            content, media = export_tex(note), "application/x-tex; charset=utf-8"
        filename = f"cogniverse-note-{note_id}.{format}"
        return Response(
            content,
            media_type=media,
            headers={"Content-Disposition": f"attachment; filename={quote(filename)}"},
        )

    # -- photo-test annotation ---------------------------------------
    @app.get("/api/v1/photo-test/formulas")
    def photo_test_formulas(
        status: str | None = Query(default=None, pattern="^(pending|uploaded|approved|rejected)$"),
        q: str | None = Query(default=None, max_length=120),
    ):
        return {
            "formulas": photo_test.list_formulas(
                settings.db_path, status=status, query=q
            ),
            "stats": photo_test.stats(settings.db_path),
        }

    @app.get("/api/v1/photo-test/stats")
    def photo_test_stats():
        return photo_test.stats(settings.db_path)

    @app.post("/api/v1/photo-test/formulas/{formula_id}/photo", status_code=201)
    async def upload_photo_test_sample(
        formula_id: str,
        file: UploadFile = File(...),
        writer_id: str = Form(...),
        notes: str = Form(default=""),
        capture_meta: str = Form(default="{}"),
    ):
        writer = writer_id.strip()
        if not writer or len(writer) > 64 or any(ord(char) < 32 for char in writer):
            raise HTTPException(status_code=422, detail="writer_id 必须为 1–64 个可见字符")
        if len(notes) > 2000:
            raise HTTPException(status_code=422, detail="备注过长")
        try:
            meta = json.loads(capture_meta)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="capture_meta 不是合法 JSON") from exc
        if not isinstance(meta, dict) or len(json.dumps(meta)) > 4000:
            raise HTTPException(status_code=422, detail="capture_meta 必须是小对象")
        if photo_test.get_formula(settings.db_path, formula_id) is None:
            raise HTTPException(status_code=404, detail="公式不存在")
        data = await file.read(settings.upload_max_bytes + 1)
        await file.close()
        try:
            image = decode_upload(
                data,
                max_bytes=settings.upload_max_bytes,
                max_pixels=settings.image_max_pixels,
            )
            stored = store_image(image, settings.image_dir)
        except ImageRejected as exc:
            status_code = 413 if exc.code == "FILE_TOO_LARGE" else 415 if exc.code == "UNSUPPORTED_FORMAT" else 422
            raise HTTPException(status_code=status_code, detail=exc.message) from exc
        repository.insert_image(
            settings.db_path,
            image_id=stored.image_id,
            storage_key=stored.storage_key,
            sha256=stored.sha256,
            mime=stored.mime,
            width=stored.width,
            height=stored.height,
        )
        sample, old_image_id = photo_test.upsert_sample(
            settings.db_path,
            formula_id=formula_id,
            image_id=stored.image_id,
            writer_id=writer,
            notes=notes,
            capture_meta=meta,
        )
        _delete_unreferenced_image(settings, old_image_id)
        return {
            "formula_id": formula_id,
            "sample": sample,
            "image": _public_image(
                repository.get_image(settings.db_path, stored.image_id) or {}
            ),
            "stats": photo_test.stats(settings.db_path),
        }

    @app.patch("/api/v1/photo-test/samples/{sample_id}")
    def patch_photo_test_sample(sample_id: str, body: PhotoSampleUpdate):
        sample = photo_test.update_sample(
            settings.db_path,
            sample_id,
            writer_id=body.writer_id,
            status=body.status,
            notes=body.notes,
            capture_meta=body.capture_meta,
        )
        if sample is None:
            raise HTTPException(status_code=404, detail="标注不存在")
        return {"sample": sample, "stats": photo_test.stats(settings.db_path)}

    @app.delete("/api/v1/photo-test/samples/{sample_id}")
    def delete_photo_test_sample(sample_id: str):
        image_id = photo_test.delete_sample(settings.db_path, sample_id)
        if image_id is None:
            raise HTTPException(status_code=404, detail="标注不存在")
        _delete_unreferenced_image(settings, image_id)
        return {"deleted": sample_id, "stats": photo_test.stats(settings.db_path)}

    @app.post("/api/v1/photo-test/export")
    def export_photo_test(body: PhotoExportRequest):
        try:
            result = photo_test.export_manifest(
                settings.db_path,
                image_dir=settings.image_dir,
                data_root=settings.data_root,
                overwrite=body.overwrite,
            )
        except FileExistsError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=f"图片文件缺失：{exc}") from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return result

    @app.get("/api/v1/photo-test/manifest")
    def download_photo_test_manifest():
        path = settings.data_root / "manifests" / "photo_test.jsonl"
        if not path.is_file() or not path.stat().st_size:
            raise HTTPException(status_code=404, detail="photo_test 清单尚未导出")
        return FileResponse(
            path,
            media_type="application/x-ndjson; charset=utf-8",
            filename="photo_test.jsonl",
        )

    # -- E3 review ----------------------------------------------------
    @app.get("/api/v1/e3/summary")
    def e3_summary(reviewer: str = Query(default="reviewer1", min_length=1, max_length=64)):
        try:
            return e3_review.summary(settings, reviewer)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/api/v1/e3/reviews")
    def e3_reviews(
        reviewer: str = Query(default="reviewer1", min_length=1, max_length=64),
        subset: str | None = Query(default=None, max_length=64),
        status: str | None = Query(default=None, pattern="^(pending|reviewed)$"),
        q: str | None = Query(default=None, max_length=200),
        offset: int = Query(default=0, ge=0),
        limit: int = Query(default=20, ge=1, le=100),
    ):
        try:
            return e3_review.list_reviews(settings, reviewer=reviewer, subset=subset, status=status, query=q, offset=offset, limit=limit)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/api/v1/e3/reviews/{review_id}/image")
    def e3_review_image(review_id: str):
        try:
            path = e3_review.image_for(settings, review_id)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return FileResponse(path, media_type="image/png", headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"})

    @app.patch("/api/v1/e3/reviews/{review_id}")
    def e3_save_review(review_id: str, body: E3ReviewUpdate):
        try:
            return e3_review.save_review(
                settings, review_id, reviewer=body.reviewer, error_types=body.error_types,
                simplification_or_correction=body.simplification_or_correction,
                script_attachment=body.script_attachment, denominator_scope=body.denominator_scope,
                data_issue=body.data_issue, notes=body.notes, review_status=body.review_status,
            )
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/api/v1/e3/export")
    def e3_export(reviewer: str = Query(default="reviewer1", min_length=1, max_length=64)):
        try:
            path, content = e3_review.export_csv(settings, reviewer)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return Response(content, media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f"attachment; filename={quote(path.name)}"})

    @app.get("/api/v1/e3/figure/{name}")
    def e3_figure(name: str):
        try:
            path = e3_review.figure_path(settings, name)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        media = "image/svg+xml" if path.suffix == ".svg" else "image/png"
        return FileResponse(path, media_type=media, headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"})

    # -- experiment dashboard and live monitor -----------------------
    @app.get("/api/v1/experiments/dashboard")
    def experiments_dashboard():
        return experiments.dashboard(settings)

    @app.get("/api/v1/experiments/live")
    def experiments_live():
        return experiments.live_monitor(settings)

    @app.get("/api/v1/experiments/runs/{run_id}")
    def experiments_run_detail(
        run_id: str,
        errors_only: bool = False,
        tag: str | None = None,
        writer: str | None = None,
        q: str | None = None,
        offset: int = 0,
        limit: int = 25,
    ):
        try:
            return experiments.run_detail(
                settings,
                run_id,
                errors_only=errors_only,
                tag=tag,
                writer=writer,
                query=q,
                offset=offset,
                limit=limit,
            )
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/v1/experiments/runs/{run_id}/samples/{sample_id}/image")
    def experiments_sample_image(run_id: str, sample_id: str):
        try:
            path = experiments.sample_image(settings, run_id, sample_id)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return FileResponse(
            path,
            media_type="image/png",
            headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"},
        )

    # -- read-only experiment summary ---------------------------------
    @app.get("/api/v1/experiments/summary")
    def experiments_summary():
        return _experiment_summary(settings.project_root)

    # -- static frontend ----------------------------------------------
    index = settings.static_dir / "index.html"
    assets = settings.static_dir / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")

    @app.get("/{path:path}")
    def spa(path: str):
        if path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not found")
        candidate = (settings.static_dir / path).resolve()
        if settings.static_dir.resolve() in candidate.parents and candidate.is_file():
            return FileResponse(candidate)
        if index.is_file():
            return FileResponse(index)
        raise HTTPException(status_code=503, detail="前端尚未构建，请先运行 scripts/build_web.sh")

    return app


def _delete_unreferenced_image(settings: Settings, image_id: str | None) -> None:
    if not image_id:
        return
    record = repository.get_image(settings.db_path, image_id)
    if record is None:
        return
    refs = repository.image_references(settings.db_path, image_id)
    if refs["jobs"] or refs["note_items"] or refs["notes"] or refs["photo_samples"]:
        return
    repository.delete_image(settings.db_path, image_id)
    try:
        safe_image_path(settings.image_dir, record["storage_key"]).unlink()
    except FileNotFoundError:
        pass


def _public_image(record: dict) -> dict:
    return {
        "image_id": record["id"],
        "sha256": record["sha256"],
        "mime": record["mime"],
        "width": record["width"],
        "height": record["height"],
        "created_at": record["created_at"],
    }


def _experiment_summary(root: Path) -> dict:
    runs = []
    for metrics_path in sorted((root / "results" / "runs").rglob("scored/metrics.json")):
        try:
            data = json.loads(metrics_path.read_text())
        except (OSError, ValueError):
            continue
        runs.append(
            {
                "run_id": data.get("run_id"),
                "source": str(metrics_path.parent.parent.relative_to(root)),
                "model_id": data.get("model_id"),
                "split": data.get("split"),
                "purpose": data.get("purpose"),
                "norm_em": data.get("norm_em"),
                "p50_ms": data.get("p50_ms"),
                "samples": data.get("samples"),
            }
        )
    return {
        "available": bool(runs),
        "runs": runs,
        "note": None if runs else "尚未生成真实评测汇总；不展示预置或 mock 指标。",
    }


app = create_app()
