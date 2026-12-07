#!/usr/bin/env python3
"""Drive the real local API through upload -> recognition -> note/export.

This uses only the standard library so it can run outside any uv environment.
It does not call model code directly; the API must already have real workers.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path


def json_request(url: str, *, payload: dict | None = None, timeout: float = 30) -> dict:
    data = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(
        url, data=data, headers=headers, method="POST" if payload is not None else "GET"
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def upload(base: str, image: Path) -> dict:
    boundary = uuid.uuid4().hex
    mime = mimetypes.guess_type(image.name)[0] or "application/octet-stream"
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{image.name}"\r\n'
        f"Content-Type: {mime}\r\n\r\n"
    ).encode() + image.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
    request = urllib.request.Request(
        f"{base}/api/v1/images",
        data=body,
        headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Accept": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.loads(response.read().decode("utf-8"))


def wait_job(base: str, job_id: str, timeout_s: float) -> dict:
    deadline = time.monotonic() + timeout_s
    last = None
    while time.monotonic() < deadline:
        last = json_request(f"{base}/api/v1/recognitions/{job_id}")
        if last["status"] not in {"queued", "running"}:
            return last
        time.sleep(0.5)
    raise TimeoutError(f"job {job_id} still {last and last.get('status')}")


def save_note(base: str, job: dict, output: Path) -> dict:
    note = json_request(
        f"{base}/api/v1/notes", payload={"name": "E2E 公式笔记"}, timeout=10
    )
    stored = []
    for result in job["results"]:
        if result["status"] not in {"ok", "invalid"}:
            continue
        body = json_request(
            f"{base}/api/v1/notes/{note['id']}/items",
            payload={
                "job_id": job["id"],
                "model_id": result["model_id"],
                "edited_latex": result["latex_pred"],
                "source": "model",
            },
            timeout=10,
        )
        stored.append(result["model_id"])
        note = body
    for fmt in ("md", "tex"):
        with urllib.request.urlopen(
            f"{base}/api/v1/notes/{note['id']}/export?format={fmt}", timeout=10
        ) as response:
            (output.parent / f"phase6-note.{fmt}").write_bytes(response.read())
    return {"note_id": note["id"], "items": stored, "item_count": len(note["items"])}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8110")
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument(
        "--models", nargs="+", default=["bttr", "bttr_seed7", "qwen3vl_zero", "qwen3vl_lora"]
    )
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--timeout", type=float, default=180)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--note", action="store_true")
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    base = args.base_url.rstrip("/")
    health = json_request(f"{base}/api/v1/health", timeout=10)
    models = {row["id"]: row for row in json_request(f"{base}/api/v1/models")["models"]}
    records = []
    first_job = None
    for index in range(args.repeats):
        image = upload(base, args.image)
        started = time.perf_counter()
        job = json_request(
            f"{base}/api/v1/recognitions",
            payload={"image_id": image["image_id"], "models": args.models},
            timeout=10,
        )
        job = wait_job(base, job["id"], args.timeout)
        elapsed_ms = (time.perf_counter() - started) * 1000
        first_job = first_job or job
        record = {
            "iteration": index + 1,
            "image_id": image["image_id"],
            "job_id": job["id"],
            "status": job["status"],
            "wall_ms": elapsed_ms,
            "results": [
                {
                    "model_id": row["model_id"],
                    "status": row["status"],
                    "error_code": row["error_code"],
                    "latency_ms": row["latency_ms"],
                    "model_revision": row["revision"],
                    "latex_pred": row["latex_pred"],
                    "raw_output": row["raw_output"],
                }
                for row in job["results"]
            ],
        }
        records.append(record)
        print(
            f"[{index + 1}/{args.repeats}] {job['status']} "
            + " ".join(f"{r['model_id']}={r['status']}({r['latency_ms']}ms)" for r in job["results"])
        )
        if job["status"] not in {"completed", "partial_failed"}:
            print(json.dumps(record, ensure_ascii=False, indent=2))
    summary = {
        "base_url": base,
        "image": str(args.image),
        "models": args.models,
        "health": health,
        "model_status": {
            key: {"status": value["status"], "revision": value["revision"]}
            for key, value in models.items()
        },
        "records": records,
    }
    if args.note and first_job is not None:
        summary["note"] = save_note(base, first_job, args.output)
    args.output.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    failures = [r for r in records if r["status"] not in {"completed", "partial_failed"}]
    print(f"wrote {args.output}")
    raise SystemExit(1 if failures else 0)


if __name__ == "__main__":
    main()
