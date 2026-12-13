"""API, queue and note tests. Model workers are faked here; real E2E is separate."""

from __future__ import annotations

import csv
import io
import json
import time
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

from cogniverse_app.config import ModelProfile, Settings  # noqa: E402
from cogniverse_app.main import create_app  # noqa: E402
from cogniverse_app.workers import WorkerHealth, WorkerTimeout  # noqa: E402

MODELS = ("bttr", "bttr_seed7", "qwen3vl_zero", "qwen3vl_lora")


class FakeClient:
    def __init__(self, model_id: str, *, status: str = "ready", fail: str | None = None) -> None:
        self.model_id = model_id
        self.status = status
        self.fail = fail

    def health(self, timeout: float = 2.0) -> WorkerHealth:
        return WorkerHealth(self.model_id, self.status, f"rev-{self.model_id}", "cuda:0")

    def wait_ready(self, *, timeout_s: float, poll_s: float = 1.0) -> WorkerHealth:
        return self.health()

    def recognize(self, image_bytes: bytes, *, timeout_s: float) -> dict:
        if self.fail == "timeout":
            raise WorkerTimeout("超时")
        if self.fail == "error":
            raise RuntimeError("boom")
        return {
            "status": "ok",
            "model_revision": f"rev-{self.model_id}",
            "raw_output": "x ^ { 2 }",
            "latex_pred": "x^{2}",
            "latency_ms": 12.5,
            "generated_tokens": 3,
        }


class FakePool:
    def __init__(self, *, fails: dict[str, str] | None = None, statuses: dict[str, str] | None = None) -> None:
        self.fails = fails or {}
        self.statuses = statuses or {}

    def get(self, model_id: str) -> FakeClient:
        return FakeClient(model_id, status=self.statuses.get(model_id, "ready"), fail=self.fails.get(model_id))

    def all_health(self) -> dict[str, WorkerHealth]:
        return {
            model_id: FakeClient(model_id, status=self.statuses.get(model_id, "ready")).health()
            for model_id in MODELS
        }


def build_settings(tmp_path: Path, **changes) -> Settings:
    models = {
        model_id: ModelProfile(
            model_id=model_id,
            label=model_id,
            worker_url=f"http://127.0.0.1:9{index}",
            config_path="configs/bttr.yaml",
            artifact="unused",
        )
        for index, model_id in enumerate(MODELS)
    }
    defaults = dict(
        storage_dir=tmp_path / "store",
        db_path=tmp_path / "db.sqlite3",
        static_dir=tmp_path / "dist",
        node="/bin/false",
        models=models,
        project_root=Path(__file__).resolve().parents[2],
        queue_max_jobs=4,
        upload_max_bytes=200_000,
        image_max_pixels=1_000_000,
    )
    defaults.update(changes)
    return Settings(**defaults)


def png_bytes(width: int = 80, height: int = 40) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), "white").save(buffer, "PNG")
    return buffer.getvalue()


def wait_job(client: TestClient, job_id: str, timeout: float = 5.0) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        body = client.get(f"/api/v1/recognitions/{job_id}").json()
        if body["status"] not in {"queued", "running"}:
            return body
        time.sleep(0.03)
    raise AssertionError("job did not finish")


def upload(client: TestClient, data: bytes | None = None, name: str = "formula.png") -> dict:
    response = client.post(
        "/api/v1/images",
        files={"file": (name, data or png_bytes(), "image/png")},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_upload_validation_and_image_roundtrip(tmp_path):
    with TestClient(create_app(build_settings(tmp_path), workers=FakePool())) as client:
        image = upload(client)
        assert image["width"] == 80
        preview = client.get(f"/api/v1/images/{image['image_id']}")
        assert preview.status_code == 200
        assert preview.headers["content-type"].startswith("image/png")
        assert preview.headers["x-content-type-options"] == "nosniff"

        bad = client.post(
            "/api/v1/images",
            files={"file": ("bad.png", b"not an image", "image/png")},
        )
        assert bad.status_code == 422

        gif = io.BytesIO()
        Image.new("RGB", (8, 8), "white").save(gif, "GIF")
        unsupported = client.post(
            "/api/v1/images",
            files={"file": ("a.gif", gif.getvalue(), "image/gif")},
        )
        assert unsupported.status_code == 415

        tiny = build_settings(tmp_path, upload_max_bytes=10)
        with TestClient(create_app(tiny, workers=FakePool())) as limited:
            too_large = limited.post(
                "/api/v1/images",
                files={"file": ("a.png", png_bytes(), "image/png")},
            )
            assert too_large.status_code == 413


def test_models_endpoint_lists_all_three_models(tmp_path):
    with TestClient(create_app(build_settings(tmp_path), workers=FakePool())) as client:
        rows = client.get("/api/v1/models").json()["models"]
        assert [row["id"] for row in rows] == list(MODELS)
        assert all(row["status"] == "ready" for row in rows)


def test_recognition_completes_and_partial_failure_is_visible(tmp_path):
    with TestClient(create_app(build_settings(tmp_path), workers=FakePool())) as client:
        image = upload(client)
        response = client.post(
            "/api/v1/recognitions",
            json={"image_id": image["image_id"], "models": list(MODELS)},
        )
        assert response.status_code == 202
        job = wait_job(client, response.json()["id"])
        assert job["status"] == "completed"
        assert [row["status"] for row in job["results"]] == ["ok", "ok", "ok", "ok"]

    with TestClient(
        create_app(build_settings(tmp_path / "partial"), workers=FakePool(fails={"bttr": "error"}))
    ) as client:
        image = upload(client)
        response = client.post(
            "/api/v1/recognitions",
            json={"image_id": image["image_id"], "models": list(MODELS)},
        )
        job = wait_job(client, response.json()["id"])
        assert job["status"] == "partial_failed"
        by_model = {row["model_id"]: row for row in job["results"]}
        assert by_model["bttr"]["status"] == "error"
        assert by_model["bttr_seed7"]["status"] == "ok"
        assert by_model["qwen3vl_zero"]["status"] == "ok"
        assert by_model["qwen3vl_lora"]["status"] == "ok"

    with TestClient(
        create_app(build_settings(tmp_path / "timeout"), workers=FakePool(fails={"bttr": "timeout"}))
    ) as client:
        image = upload(client)
        response = client.post(
            "/api/v1/recognitions",
            json={"image_id": image["image_id"], "models": ["bttr"]},
        )
        job = wait_job(client, response.json()["id"])
        assert job["status"] == "failed"
        assert job["results"][0]["error_code"] == "TIMEOUT"


def test_unavailable_models_and_unknown_models(tmp_path):
    with TestClient(
        create_app(
            build_settings(tmp_path),
            workers=FakePool(statuses={model: "unavailable" for model in MODELS}),
        )
    ) as client:
        image = upload(client)
        response = client.post(
            "/api/v1/recognitions",
            json={"image_id": image["image_id"], "models": list(MODELS)},
        )
        assert response.status_code == 503

    with TestClient(create_app(build_settings(tmp_path / "unknown"), workers=FakePool())) as client:
        image = upload(client)
        response = client.post(
            "/api/v1/recognitions",
            json={"image_id": image["image_id"], "models": ["bttr", "not_a_model"]},
        )
        assert response.status_code == 422


def test_notes_persist_and_export(tmp_path):
    settings = build_settings(tmp_path)
    with TestClient(create_app(settings, workers=FakePool())) as client:
        image = upload(client)
        response = client.post(
            "/api/v1/recognitions",
            json={"image_id": image["image_id"], "models": ["bttr"]},
        )
        job = wait_job(client, response.json()["id"])
        note = client.post("/api/v1/notes", json={"name": "第二章"}).json()
        added = client.post(
            f"/api/v1/notes/{note['id']}/items",
            json={
                "job_id": job["id"],
                "model_id": "bttr",
                "edited_latex": r"x^{2}+1",
                "source": "model",
            },
        )
        assert added.status_code == 201
        item = added.json()["items"][0]
        assert item["edited_latex"] == r"x^{2}+1"
        assert item["model_id"] == "bttr"

        unsafe = client.post(
            f"/api/v1/notes/{note['id']}/items",
            json={"edited_latex": r"\input{/etc/passwd}", "source": "manual"},
        )
        assert unsafe.status_code == 422

        markdown = client.get(f"/api/v1/notes/{note['id']}/export?format=md")
        assert markdown.status_code == 200
        assert "x^{2}+1" in markdown.text
        assert "attachment" in markdown.headers["content-disposition"]
        tex = client.get(f"/api/v1/notes/{note['id']}/export?format=tex")
        assert tex.status_code == 200
        assert r"\documentclass" in tex.text

    with TestClient(create_app(settings, workers=FakePool())) as client:
        meta = client.get(f"/api/v1/notes/{note['id']}").json()
        assert meta["name"] == "第二章"
        assert len(meta["items"]) == 1


def test_delete_referenced_image_and_queue_limit(tmp_path):
    with TestClient(create_app(build_settings(tmp_path), workers=FakePool())) as client:
        image = upload(client)
        response = client.post(
            "/api/v1/recognitions",
            json={"image_id": image["image_id"], "models": ["bttr"]},
        )
        wait_job(client, response.json()["id"])
        assert client.delete(f"/api/v1/images/{image['image_id']}").status_code == 409

    with TestClient(
        create_app(build_settings(tmp_path / "queue", queue_max_jobs=0), workers=FakePool())
    ) as client:
        image = upload(client)
        response = client.post(
            "/api/v1/recognitions",
            json={"image_id": image["image_id"], "models": ["bttr"]},
        )
        assert response.status_code == 429


def test_markdown_content_roundtrip_and_exports(tmp_path):
    with TestClient(create_app(build_settings(tmp_path), workers=FakePool())) as client:
        note = client.post(
            "/api/v1/notes",
            json={
                "name": "线性代数",
                "content_md": "# 特征值\n\n设 $A$ 可对角化：\n\n$$\nA = P D P^{-1}\n$$\n\n- 特征向量\n- 100% 手写\n",
            },
        ).json()
        assert "# 特征值" in note["content_md"]

        updated = client.patch(
            f"/api/v1/notes/{note['id']}",
            json={"content_md": "## 新标题\n\n任意 Markdown 内容，50% 文本。\n"},
        )
        assert updated.status_code == 200
        assert updated.json()["content_md"].startswith("## 新标题")

        markdown = client.get(f"/api/v1/notes/{note['id']}/export?format=md")
        assert markdown.status_code == 200
        assert "## 新标题" in markdown.text
        assert "50% 文本" in markdown.text

        tex = client.get(f"/api/v1/notes/{note['id']}/export?format=tex")
        assert tex.status_code == 200
        assert r"\subsection*{新标题}" in tex.text
        assert r"50\% 文本" in tex.text

        empty = client.patch(f"/api/v1/notes/{note['id']}", json={"content_md": ""})
        assert empty.status_code == 200
        assert client.get(f"/api/v1/notes/{note['id']}/export?format=md").status_code == 409


def test_v1_note_items_are_backfilled_into_markdown(tmp_path):
    import sqlite3

    db = tmp_path / "v1.sqlite3"
    connection = sqlite3.connect(db)
    connection.executescript(
        """
        CREATE TABLE notes (
            id TEXT PRIMARY KEY, name TEXT NOT NULL,
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE note_items (
            id TEXT PRIMARY KEY, note_id TEXT NOT NULL,
            prediction_id TEXT, source TEXT NOT NULL, edited_latex TEXT NOT NULL,
            sort_order INTEGER NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        INSERT INTO notes VALUES ('n1', '旧笔记', '2026-01-01', '2026-01-01');
        INSERT INTO note_items VALUES
          ('i1', 'n1', NULL, 'manual', 'x^{2}', 0, '2026-01-01', '2026-01-01'),
          ('i2', 'n1', NULL, 'manual', '\\frac{a}{b}', 1, '2026-01-01', '2026-01-01');
        """
    )
    connection.commit()
    connection.close()

    settings = build_settings(tmp_path, db_path=db)
    with TestClient(create_app(settings, workers=FakePool(), start_dispatcher=False)) as client:
        note = client.get("/api/v1/notes/n1").json()
        assert note["content_md"] == "$$\nx^{2}\n$$\n\n$$\n\\frac{a}{b}\n$$"
        assert note["item_count"] == 2


def test_note_image_reference_blocks_image_delete(tmp_path):
    with TestClient(create_app(build_settings(tmp_path), workers=FakePool())) as client:
        image = upload(client)
        note = client.post(
            "/api/v1/notes",
            json={
                "name": "图片笔记",
                "content_md": f"![示例](/api/v1/images/{image['image_id']})",
            },
        ).json()
        blocked = client.delete(f"/api/v1/images/{image['image_id']}")
        assert blocked.status_code == 409
        client.patch(f"/api/v1/notes/{note['id']}", json={"content_md": "已删除图片引用"})
        allowed = client.delete(f"/api/v1/images/{image['image_id']}")
        assert allowed.status_code == 200


def test_photo_test_annotation_upload_approve_and_export(tmp_path):
    project = tmp_path / "project"
    (project / "data" / "manifests").mkdir(parents=True)
    formulas = tmp_path / "formulas.json"
    formulas.write_text(
        json.dumps(
            {
                "formulas": [
                    {"latex": "x^{2}+1", "category": "多项式"},
                    {"latex": "\\frac{a}{b}", "category": "分式"},
                ]
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    settings = build_settings(
        tmp_path,
        project_root=project,
        photo_formulas_path=formulas,
    )
    with TestClient(create_app(settings, workers=FakePool())) as client:
        catalogue = client.get("/api/v1/photo-test/formulas").json()
        assert [row["id"] for row in catalogue["formulas"]] == ["pt-001", "pt-002"]
        assert catalogue["stats"]["pending"] == 2

        response = client.post(
            "/api/v1/photo-test/formulas/pt-001/photo",
            files={"file": ("photo.png", png_bytes(), "image/png")},
            data={
                "writer_id": "writer-test",
                "notes": "first attempt",
                "capture_meta": json.dumps({"lighting": "均匀"}),
            },
        )
        assert response.status_code == 201, response.text
        sample = response.json()["sample"]
        assert sample["status"] == "uploaded"
        assert response.json()["stats"]["uploaded"] == 1

        patched = client.patch(
            f"/api/v1/photo-test/samples/{sample['id']}",
            json={"status": "approved", "notes": "ok"},
        )
        assert patched.status_code == 200
        assert patched.json()["sample"]["status"] == "approved"

        exported = client.post("/api/v1/photo-test/export", json={"overwrite": False})
        assert exported.status_code == 200, exported.text
        assert exported.json()["count"] == 1
        assert (project / "data" / "manifests" / "photo_test.jsonl").is_file()
        assert (project / "data" / "photo_test" / "fingerprint.json").is_file()

        from cogniverse.data.manifest import frozen_manifest

        fingerprint, manifest, rows = frozen_manifest(project / "data", "photo_test")
        assert fingerprint["count"] == 1
        assert manifest.name == "photo_test.jsonl"
        assert rows[0].sample_id == "photo_test_0001"
        assert rows[0].latex_target == "x^{2}+1"
        assert rows[0].writer_id == "writer-test"

        again = client.post("/api/v1/photo-test/export", json={"overwrite": False})
        assert again.status_code == 409
        replaced = client.post(
            "/api/v1/photo-test/formulas/pt-002/photo",
            files={"file": ("photo2.png", png_bytes(90, 50), "image/png")},
            data={"writer_id": "writer-test", "notes": "", "capture_meta": "{}"},
        )
        assert replaced.status_code == 201


def test_experiment_dashboard_reads_real_metrics(tmp_path):
    project = tmp_path / "project"
    run = project / "results" / "runs" / "phase5-e1-bttr-test2014"
    run.mkdir(parents=True)
    (run / "scored").mkdir()
    (run / "scored" / "metrics.json").write_text(
        json.dumps(
            {
                "run_id": "phase5-e1-bttr-test2014",
                "model_id": "bttr",
                "split": "test2014",
                "purpose": "frozen_eval",
                "norm_em": 0.5,
                "raw_em": 0.25,
                "ser": 0.1,
                "ned": 0.2,
                "failure_rate": 0.0,
                "render_rate": 1.0,
                "p50_ms": 12.0,
                "p95_ms": 20.0,
                "samples": 4,
            }
        ),
        encoding="utf-8",
    )
    (run / "run_meta.json").write_text(
        json.dumps(
            {
                "plan": {
                    "run_id": "phase5-e1-bttr-test2014",
                    "model_id": "bttr",
                    "split": "test2014",
                    "purpose": "frozen_eval",
                    "sample_ids": ["a", "b", "c", "d"],
                },
                "started_at": "2026-12-07T00:00:00+00:00",
            }
        ),
        encoding="utf-8",
    )
    (run / "predictions.jsonl").write_text(
        "\n".join(json.dumps({"status": "ok", "latency_ms": 10}) for _ in range(2)) + "\n",
        encoding="utf-8",
    )
    settings = build_settings(tmp_path, project_root=project)
    with TestClient(create_app(settings, workers=FakePool())) as client:
        dashboard = client.get("/api/v1/experiments/dashboard").json()
        assert dashboard["counts"]["runs"] == 1
        assert dashboard["runs"][0]["norm_em"] == 0.5
        live = client.get("/api/v1/experiments/live").json()
        assert live["evaluations"][0]["done"] == 2
        assert live["evaluations"][0]["expected"] == 4


def test_experiment_run_detail_lists_samples_bad_cases_and_images(tmp_path):
    project = tmp_path / "project"
    (project / "data/manifests").mkdir(parents=True)
    (project / "data/processed/images/val").mkdir(parents=True)
    rows = []
    for index, (sample_id, gold) in enumerate((("val_0001", "x^{2}+1"), ("val_0002", r"\frac{a}{b}")), 1):
        image_path = project / f"data/processed/images/val/{sample_id}.png"
        Image.new("RGB", (60, 30), "white").save(image_path)
        rows.append(
            {
                "sample_id": sample_id,
                "source": "fixture",
                "source_id": sample_id,
                "split": "val",
                "image_path": f"processed/images/val/{sample_id}.png",
                "latex_raw": gold,
                "latex_target": gold,
                "width": 60,
                "height": 30,
                "sha256": "0" * 64,
                "pixel_sha256": "1" * 64,
                "phash": "0" * 16,
                "group_id": "writer:w1",
                "writer_id": "w1" if index == 1 else "w2",
                "tags": ["superscript"] if index == 1 else ["fraction"],
                "token_count": 4,
            }
        )
    with (project / "data/manifests/val.jsonl").open("w", encoding="utf-8") as file:
        for row in rows:
            file.write(json.dumps(row) + "\n")
    run = project / "results/runs/detail-fixture"
    (run / "scored").mkdir(parents=True)
    (run / "run_meta.json").write_text(
        json.dumps(
            {
                "plan": {
                    "run_id": "detail-fixture",
                    "model_id": "bttr",
                    "split": "val",
                    "purpose": "frozen_eval",
                    "sample_ids": ["val_0001", "val_0002"],
                }
            }
        )
    )
    predictions = [
        {"sample_id": "val_0001", "status": "ok", "raw_output": "x ^ { 2 } + 1", "latex_pred": "x^{2}+1", "error_code": None},
        {"sample_id": "val_0002", "status": "ok", "raw_output": r"\frac{a}{c}", "latex_pred": r"\frac{a}{c}", "error_code": None},
    ]
    (run / "predictions.jsonl").write_text("".join(json.dumps(row) + "\n" for row in predictions))
    metrics = [
        {"sample_id": "val_0001", "norm_match": True, "raw_match": False, "renderable": True, "symbol_edits": 0, "target_tokens": 4},
        {"sample_id": "val_0002", "norm_match": False, "raw_match": False, "renderable": True, "symbol_edits": 2, "target_tokens": 4},
    ]
    (run / "scored/sample_metrics.jsonl").write_text("".join(json.dumps(row) + "\n" for row in metrics))
    (run / "scored/metrics.json").write_text(
        json.dumps({"run_id": "detail-fixture", "model_id": "bttr", "split": "val", "purpose": "frozen_eval", "samples": 2, "norm_em": 0.5})
    )

    settings = build_settings(tmp_path, project_root=project)
    with TestClient(create_app(settings, workers=FakePool())) as client:
        response = client.get("/api/v1/experiments/runs/detail-fixture?limit=1")
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["summary"]["samples"] == 2
        assert body["summary"]["errors"] == 1
        assert body["pagination"]["filtered"] == 2
        assert len(body["samples"]) == 1
        assert body["bad_cases"][0]["sample_id"] == "val_0002"
        assert body["bad_cases"][0]["symbol_edits"] == 2
        assert body["available_runs"][0]["run_id"] == "detail-fixture"

        image = client.get(body["samples"][0]["image_url"])
        assert image.status_code == 200
        assert image.headers["content-type"].startswith("image/png")

        errors = client.get("/api/v1/experiments/runs/detail-fixture?errors_only=true")
        assert errors.status_code == 200
        assert errors.json()["pagination"]["filtered"] == 1
        assert errors.json()["samples"][0]["sample_id"] == "val_0002"

        tagged = client.get("/api/v1/experiments/runs/detail-fixture?tag=fraction")
        assert tagged.status_code == 200
        assert tagged.json()["pagination"]["filtered"] == 1

        missing = client.get("/api/v1/experiments/runs/not-a-run")
        assert missing.status_code == 404


def test_e3_summary_review_image_save_and_export(tmp_path):
    project = tmp_path / "project"
    (project / "data/manifests").mkdir(parents=True)
    (project / "reports/phase5").mkdir(parents=True)
    (project / "results/summary").mkdir(parents=True)
    Image.new("RGB", (80, 40), "white").save(project / "data/e3-case.png")
    (project / "data/manifests/test2019.jsonl").write_text(
        json.dumps({"sample_id": "e3_sample", "image_path": "e3-case.png", "split": "test2019", "latex_raw": "x ^ { 2 }"}) + "\n",
        encoding="utf-8",
    )
    fields = [
        "review_id", "subset", "model", "corpus", "split", "sample_id", "writer_id", "category",
        "tags", "target_tokens", "gold", "pred", "m1_pred", "m2_pred", "m3_pred",
        "auto_types", "auto_script", "auto_denominator", "auto_simplification",
        "review_mode", "reviewer1", "reviewer2", "review_status",
        "review_error_types", "review_simplification_or_correction",
        "review_script_attachment", "review_denominator_scope", "data_issue", "notes",
    ]
    with (project / "reports/phase5/e3_manual_review.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerow({
            "review_id": "e3-0001", "subset": "e1_error_sample", "model": "bttr", "corpus": "E1",
            "split": "test2019", "sample_id": "e3_sample", "writer_id": "", "category": "",
            "tags": "subscript", "target_tokens": "4", "gold": "x^{2}", "pred": "x^{3}",
            "m1_pred": "x^{3}", "m2_pred": "x^{2}", "m3_pred": "x^{2}",
            "auto_types": "substitution", "auto_script": "0", "auto_denominator": "0",
            "auto_simplification": "0", "review_mode": "assistant_single_provisional",
            "reviewer1": "assistant", "reviewer2": "", "review_status": "provisional",
            "review_error_types": "substitution", "review_simplification_or_correction": "not_observed",
            "review_script_attachment": "not_observed", "review_denominator_scope": "not_observed",
            "data_issue": "", "notes": "",
        })
    (project / "results/summary/e3_group_metrics.json").write_text(
        json.dumps({"seed": 20261213, "train_length_thresholds": {"n": 1, "t1": 8, "t2": 19}, "groups": []}),
        encoding="utf-8",
    )
    (project / "results/summary/e3_review_summary.json").write_text(
        json.dumps({"review_mode": "assistant_single_provisional", "human_reviewed": False, "n": 1}),
        encoding="utf-8",
    )
    settings = build_settings(tmp_path, project_root=project)
    with TestClient(create_app(settings, workers=FakePool(), start_dispatcher=False)) as client:
        summary = client.get("/api/v1/e3/summary?reviewer=reviewer1")
        assert summary.status_code == 200, summary.text
        assert summary.json()["summary"]["progress"]["total"] == 1
        listing = client.get("/api/v1/e3/reviews?reviewer=reviewer1")
        assert listing.status_code == 200, listing.text
        row = listing.json()["rows"][0]
        assert row["review_id"] == "e3-0001"
        assert row["saved_review"]["review_status"] == "pending"
        assert row["gold_raw"] == "x ^ { 2 }"
        image = client.get(row["image_url"])
        assert image.status_code == 200
        assert image.headers["content-type"].startswith("image/png")
        saved = client.patch(
            "/api/v1/e3/reviews/e3-0001",
            json={
                "reviewer": "reviewer1", "error_types": ["substitution", "structure"],
                "simplification_or_correction": "not_observed", "script_attachment": "confirmed",
                "denominator_scope": "not_observed", "data_issue": "", "notes": "checked",
                "review_status": "reviewed",
            },
        )
        assert saved.status_code == 200, saved.text
        assert saved.json()["saved_review"]["script_attachment"] == "confirmed"
        reviewed = client.get("/api/v1/e3/reviews?reviewer=reviewer1&status=reviewed")
        assert reviewed.json()["filtered"] == 1
        export = client.get("/api/v1/e3/export?reviewer=reviewer1")
        assert export.status_code == 200
        assert "saved_review_status" in export.text
        assert ",reviewed," in export.text
