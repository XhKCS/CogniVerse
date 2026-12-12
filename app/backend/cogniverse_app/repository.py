"""Parameterized SQL operations for images, jobs, predictions and notes."""

from __future__ import annotations

import json
import uuid
from pathlib import Path

from .db import now, reader, transaction

JOB_STATUSES = ("queued", "running", "completed", "partial_failed", "failed")


def _row(row) -> dict | None:
    return dict(row) if row is not None else None


def insert_image(path: Path, *, image_id: str, storage_key: str, sha256: str, mime: str, width: int, height: int) -> dict:
    with transaction(path) as connection:
        connection.execute(
            "INSERT INTO images(id, storage_key, sha256, mime, width, height, created_at) VALUES (?,?,?,?,?,?,?)",
            (image_id, storage_key, sha256, mime, width, height, now()),
        )
        return _row(connection.execute("SELECT * FROM images WHERE id = ?", (image_id,)).fetchone())


def get_image(path: Path, image_id: str) -> dict | None:
    with reader(path) as connection:
        return _row(connection.execute("SELECT * FROM images WHERE id = ?", (image_id,)).fetchone())


def image_references(path: Path, image_id: str) -> dict:
    with reader(path) as connection:
        jobs = connection.execute("SELECT COUNT(*) FROM jobs WHERE image_id = ?", (image_id,)).fetchone()[0]
        items = connection.execute(
            "SELECT COUNT(*) FROM note_items ni JOIN predictions p ON p.id = ni.prediction_id "
            "JOIN jobs j ON j.id = p.job_id WHERE j.image_id = ?",
            (image_id,),
        ).fetchone()[0]
        notes = connection.execute(
            "SELECT COUNT(*) FROM notes WHERE content_md LIKE ?",
            (f"%/api/v1/images/{image_id}%",),
        ).fetchone()[0]
        photos = connection.execute(
            "SELECT COUNT(*) FROM photo_samples WHERE image_id = ?", (image_id,)
        ).fetchone()[0]
    return {"jobs": jobs, "note_items": items, "notes": notes, "photo_samples": photos}


def delete_image(path: Path, image_id: str) -> bool:
    with transaction(path) as connection:
        cursor = connection.execute("DELETE FROM images WHERE id = ?", (image_id,))
        return cursor.rowcount == 1


def create_job(path: Path, *, image_id: str, models: list[str]) -> dict:
    job_id = str(uuid.uuid4())
    stamp = now()
    with transaction(path) as connection:
        if connection.execute("SELECT 1 FROM images WHERE id = ?", (image_id,)).fetchone() is None:
            raise KeyError(image_id)
        connection.execute(
            "INSERT INTO jobs(id, image_id, status, requested_models_json, created_at, updated_at) "
            "VALUES (?,?,?,?,?,?)",
            (job_id, image_id, "queued", json.dumps(models), stamp, stamp),
        )
        for model_id in models:
            connection.execute(
                "INSERT INTO predictions(id, job_id, model_id, status, created_at, updated_at) "
                "VALUES (?,?,?,?,?,?)",
                (str(uuid.uuid4()), job_id, model_id, "pending", stamp, stamp),
            )
    return get_job(path, job_id)


def get_job(path: Path, job_id: str) -> dict | None:
    with reader(path) as connection:
        job = _row(connection.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone())
        if job is None:
            return None
        job["requested_models"] = json.loads(job.pop("requested_models_json"))
        job["results"] = [
            _public_prediction(dict(row))
            for row in connection.execute(
                "SELECT * FROM predictions WHERE job_id = ? ORDER BY rowid", (job_id,)
            ).fetchall()
        ]
    return job


def list_jobs(path: Path, *, limit: int = 20) -> list[dict]:
    with reader(path) as connection:
        rows = connection.execute(
            "SELECT j.*, i.width, i.height FROM jobs j JOIN images i ON i.id = j.image_id "
            "ORDER BY j.created_at DESC LIMIT ?",
            (max(1, min(limit, 100)),),
        ).fetchall()
    return [
        {
            **_public_job(dict(row)),
            "width": row["width"],
            "height": row["height"],
        }
        for row in rows
    ]


def _public_job(job: dict) -> dict:
    job = dict(job)
    job["requested_models"] = json.loads(job.pop("requested_models_json"))
    return job


def _public_prediction(prediction: dict) -> dict:
    prediction = dict(prediction)
    prediction["renderable"] = (
        None if prediction["renderable"] is None else bool(prediction["renderable"])
    )
    for key in ("raw_output", "latex_pred"):
        if prediction.get(key) is None:
            prediction[key] = ""
    return prediction


def set_job_status(path: Path, job_id: str, status: str, error_code: str | None = None) -> None:
    with transaction(path) as connection:
        connection.execute(
            "UPDATE jobs SET status = ?, error_code = ?, updated_at = ? WHERE id = ?",
            (status, error_code, now(), job_id),
        )


def set_prediction_running(path: Path, job_id: str, model_id: str) -> None:
    with transaction(path) as connection:
        connection.execute(
            "UPDATE predictions SET status = 'running', updated_at = ? "
            "WHERE job_id = ? AND model_id = ?",
            (now(), job_id, model_id),
        )


def set_prediction_result(path: Path, job_id: str, model_id: str, result: dict) -> None:
    with transaction(path) as connection:
        connection.execute(
            "UPDATE predictions SET status = ?, revision = ?, raw_output = ?, latex_pred = ?, "
            "latency_ms = ?, error_code = ?, error_message = ?, finish_reason = ?, "
            "renderable = ?, generated_tokens = ?, updated_at = ? "
            "WHERE job_id = ? AND model_id = ?",
            (
                result.get("status", "error"),
                result.get("model_revision", ""),
                result.get("raw_output", ""),
                result.get("latex_pred", ""),
                result.get("latency_ms"),
                result.get("error_code"),
                result.get("error_message"),
                result.get("finish_reason"),
                None if result.get("renderable") is None else int(bool(result["renderable"])),
                result.get("generated_tokens"),
                now(),
                job_id,
                model_id,
            ),
        )


def job_progress(path: Path, job_id: str) -> tuple[list[dict], str | None, str | None]:
    with reader(path) as connection:
        job = connection.execute(
            "SELECT status, error_code FROM jobs WHERE id = ?", (job_id,)
        ).fetchone()
        predictions = connection.execute(
            "SELECT status FROM predictions WHERE job_id = ?", (job_id,)
        ).fetchall()
    if job is None:
        raise KeyError(job_id)
    return [dict(row) for row in predictions], job["status"], job["error_code"]


def recover_jobs(path: Path) -> list[str]:
    """Mark interrupted work failed and return queued job IDs for redispatch."""
    stamp = now()
    with transaction(path) as connection:
        running = connection.execute("SELECT id FROM jobs WHERE status = 'running'").fetchall()
        for row in running:
            connection.execute(
                "UPDATE jobs SET status = 'failed', error_code = 'INTERRUPTED', updated_at = ? WHERE id = ?",
                (stamp, row["id"]),
            )
            connection.execute(
                "UPDATE predictions SET status = 'error', error_code = 'INTERRUPTED', "
                "error_message = '服务重启，任务中断', updated_at = ? WHERE job_id = ?",
                (stamp, row["id"]),
            )
        queued = [
            row["id"]
            for row in connection.execute(
                "SELECT id FROM jobs WHERE status = 'queued' ORDER BY created_at"
            ).fetchall()
        ]
        for job_id in queued:
            connection.execute(
                "UPDATE predictions SET status = 'pending', updated_at = ? WHERE job_id = ? AND status = 'pending'",
                (stamp, job_id),
            )
    return queued


def create_note(path: Path, name: str, content_md: str = "") -> dict:
    note_id = str(uuid.uuid4())
    stamp = now()
    with transaction(path) as connection:
        connection.execute(
            "INSERT INTO notes(id, name, content_md, created_at, updated_at) "
            "VALUES (?,?,?,?,?)",
            (note_id, name, content_md, stamp, stamp),
        )
    return get_note(path, note_id)


def list_notes(path: Path, *, query: str | None = None) -> list[dict]:
    sql = (
        "SELECT n.id, n.name, n.created_at, n.updated_at, COUNT(ni.id) AS item_count, "
        "substr(n.content_md, 1, 240) AS preview FROM notes n "
        "LEFT JOIN note_items ni ON ni.note_id = n.id "
    )
    params: tuple = ()
    if query:
        sql += "WHERE n.name LIKE ? "
        params = (f"%{query}%",)
    sql += "GROUP BY n.id ORDER BY n.updated_at DESC"
    with reader(path) as connection:
        return [dict(row) for row in connection.execute(sql, params).fetchall()]


def get_note(path: Path, note_id: str) -> dict | None:
    with reader(path) as connection:
        note = _row(connection.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone())
        if note is None:
            return None
        items = connection.execute(
            "SELECT ni.*, p.model_id, p.revision, p.raw_output, p.status AS prediction_status "
            "FROM note_items ni LEFT JOIN predictions p ON p.id = ni.prediction_id "
            "WHERE ni.note_id = ? ORDER BY ni.sort_order, ni.created_at",
            (note_id,),
        ).fetchall()
    note["items"] = [dict(row) for row in items]
    note["item_count"] = len(note["items"])
    note["preview"] = (note.get("content_md") or "")[:240]
    return note


def update_note(
    path: Path,
    note_id: str,
    *,
    name: str | None = None,
    content_md: str | None = None,
) -> dict | None:
    fields, params = [], []
    if name is not None:
        fields.append("name = ?")
        params.append(name)
    if content_md is not None:
        fields.append("content_md = ?")
        params.append(content_md)
    if not fields:
        return get_note(path, note_id)
    fields.append("updated_at = ?")
    params.append(now())
    with transaction(path) as connection:
        cursor = connection.execute(
            f"UPDATE notes SET {', '.join(fields)} WHERE id = ?",
            (*params, note_id),
        )
        if cursor.rowcount == 0:
            return None
    return get_note(path, note_id)


def rename_note(path: Path, note_id: str, name: str) -> dict | None:
    return update_note(path, note_id, name=name)


def delete_note(path: Path, note_id: str) -> bool:
    with transaction(path) as connection:
        return connection.execute("DELETE FROM notes WHERE id = ?", (note_id,)).rowcount == 1


def get_prediction(path: Path, job_id: str, model_id: str) -> dict | None:
    with reader(path) as connection:
        return _row(
            connection.execute(
                "SELECT * FROM predictions WHERE job_id = ? AND model_id = ?",
                (job_id, model_id),
            ).fetchone()
        )


def add_note_item(
    path: Path,
    note_id: str,
    *,
    prediction_id: str | None,
    source: str,
    edited_latex: str,
) -> dict | None:
    stamp = now()
    item_id = str(uuid.uuid4())
    with transaction(path) as connection:
        if connection.execute("SELECT 1 FROM notes WHERE id = ?", (note_id,)).fetchone() is None:
            return None
        if prediction_id is not None and connection.execute(
            "SELECT 1 FROM predictions WHERE id = ?", (prediction_id,)
        ).fetchone() is None:
            raise KeyError(prediction_id)
        order = connection.execute(
            "SELECT COALESCE(MAX(sort_order), -1) + 1 FROM note_items WHERE note_id = ?",
            (note_id,),
        ).fetchone()[0]
        connection.execute(
            "INSERT INTO note_items(id, note_id, prediction_id, source, edited_latex, "
            "sort_order, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?)",
            (item_id, note_id, prediction_id, source, edited_latex, order, stamp, stamp),
        )
        # Keep the Markdown body in sync for the legacy formula-item API.
        row = connection.execute(
            "SELECT content_md FROM notes WHERE id = ?", (note_id,)
        ).fetchone()
        body = (row["content_md"] if row else "").rstrip()
        block = f"$$\n{edited_latex}\n$$"
        body = f"{body}\n\n{block}" if body else block
        connection.execute(
            "UPDATE notes SET content_md = ?, updated_at = ? WHERE id = ?",
            (body + "\n", stamp, note_id),
        )
    return get_note(path, note_id)


def update_note_item(
    path: Path, note_id: str, item_id: str, *, edited_latex: str | None, sort_order: int | None
) -> dict | None:
    fields, params = [], []
    if edited_latex is not None:
        fields.append("edited_latex = ?")
        params.append(edited_latex)
    if sort_order is not None:
        fields.append("sort_order = ?")
        params.append(sort_order)
    if not fields:
        return get_note(path, note_id)
    fields.append("updated_at = ?")
    params.append(now())
    with transaction(path) as connection:
        cursor = connection.execute(
            f"UPDATE note_items SET {', '.join(fields)} WHERE id = ? AND note_id = ?",
            (*params, item_id, note_id),
        )
        if cursor.rowcount == 0:
            return None
        connection.execute("UPDATE notes SET updated_at = ? WHERE id = ?", (now(), note_id))
    return get_note(path, note_id)


def delete_note_item(path: Path, note_id: str, item_id: str) -> bool:
    with transaction(path) as connection:
        cursor = connection.execute(
            "DELETE FROM note_items WHERE id = ? AND note_id = ?", (item_id, note_id)
        )
        if cursor.rowcount:
            connection.execute("UPDATE notes SET updated_at = ? WHERE id = ?", (now(), note_id))
        return cursor.rowcount == 1
