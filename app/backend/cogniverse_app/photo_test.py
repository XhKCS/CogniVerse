"""Photo-test formula catalogue, annotation records and frozen export.

The app database is used only as an annotation workbench.  The experimental
manifest is written as a separate frozen artefact under ``data/photo_test`` so
the existing Phase 1 CROHME fingerprint never changes when photos are added.
"""

from __future__ import annotations

import json
import math
import shutil
import uuid
from collections import Counter
from hashlib import sha256
from pathlib import Path

from PIL import Image

from cogniverse.common.files import sha256_file, write_json, write_jsonl
from cogniverse.common.latex import analyze_latex, structure

from .db import now, reader, transaction

SAMPLE_STATUSES = ("uploaded", "approved", "rejected")
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}


def _decode_tags(value: str | None) -> list[str]:
    if not value:
        return []
    try:
        tags = json.loads(value)
    except ValueError:
        return []
    return [str(tag) for tag in tags] if isinstance(tags, list) else []


def _decode_meta(value: str | None) -> dict:
    if not value:
        return {}
    try:
        meta = json.loads(value)
    except ValueError:
        return {}
    return meta if isinstance(meta, dict) else {}


def seed_formulas(db_path: Path, formulas_path: Path) -> int:
    """Load the curated formula list once. Existing annotations are never reset."""
    with reader(db_path) as connection:
        existing = connection.execute("SELECT COUNT(*) FROM photo_formulas").fetchone()[0]
    if existing:
        return existing
    if not formulas_path.is_file():
        return 0
    payload = json.loads(formulas_path.read_text(encoding="utf-8"))
    rows = payload.get("formulas") if isinstance(payload, dict) else payload
    if not isinstance(rows, list) or not rows:
        raise ValueError("photo_test formulas must be a non-empty JSON list")
    stamp = now()
    seen_latex: set[str] = set()
    with transaction(db_path) as connection:
        for seq, row in enumerate(rows, 1):
            latex = str(row.get("latex", "")).strip()
            analysis = analyze_latex(latex)
            if analysis.error:
                raise ValueError(f"Invalid photo-test formula #{seq}: {analysis.error}")
            if latex in seen_latex:
                raise ValueError(f"Duplicate photo-test formula #{seq}")
            seen_latex.add(latex)
            connection.execute(
                "INSERT INTO photo_formulas(id, seq, latex_raw, latex_target, category, "
                "tags_json, created_at) VALUES (?,?,?,?,?,?,?)",
                (
                    f"pt-{seq:03d}",
                    seq,
                    latex,
                    analysis.latex,
                    str(row.get("category", "未分类")),
                    json.dumps(structure(analysis.tokens), ensure_ascii=False),
                    stamp,
                ),
            )
    return len(rows)


def list_formulas(
    db_path: Path, *, status: str | None = None, query: str | None = None
) -> list[dict]:
    sql = (
        "SELECT f.id, f.seq, f.latex_raw, f.latex_target, f.category, f.tags_json, "
        "s.id AS sample_id, s.image_id, s.writer_id, s.status AS sample_status, "
        "s.notes AS sample_notes, s.capture_meta_json, s.updated_at AS sample_updated_at "
        "FROM photo_formulas f LEFT JOIN photo_samples s ON s.formula_id = f.id "
    )
    clauses, params = [], []
    if status == "pending":
        clauses.append("s.id IS NULL")
    elif status in SAMPLE_STATUSES:
        clauses.append("s.status = ?")
        params.append(status)
    elif status is not None:
        raise ValueError(f"Unknown photo status: {status}")
    if query:
        clauses.append("(f.latex_raw LIKE ? OR f.category LIKE ? OR f.id LIKE ?)")
        pattern = f"%{query}%"
        params.extend([pattern, pattern, pattern])
    if clauses:
        sql += "WHERE " + " AND ".join(clauses) + " "
    sql += "ORDER BY f.seq"
    with reader(db_path) as connection:
        rows = [dict(row) for row in connection.execute(sql, params).fetchall()]
    for row in rows:
        row["tags"] = _decode_tags(row.pop("tags_json"))
        row["capture_meta"] = _decode_meta(row.pop("capture_meta_json"))
        row["status"] = row.pop("sample_status") or "pending"
        row["notes"] = row.pop("sample_notes") or ""
    return rows


def get_formula(db_path: Path, formula_id: str) -> dict | None:
    rows = list_formulas(db_path)
    return next((row for row in rows if row["id"] == formula_id), None)


def stats(db_path: Path) -> dict:
    with reader(db_path) as connection:
        total = connection.execute("SELECT COUNT(*) FROM photo_formulas").fetchone()[0]
        rows = connection.execute(
            "SELECT status, COUNT(*) AS n FROM photo_samples GROUP BY status"
        ).fetchall()
        categories = connection.execute(
            "SELECT f.category, COUNT(*) AS n, "
            "SUM(CASE WHEN s.status = 'approved' THEN 1 ELSE 0 END) AS approved "
            "FROM photo_formulas f LEFT JOIN photo_samples s ON s.formula_id = f.id "
            "GROUP BY f.category ORDER BY MIN(f.seq)"
        ).fetchall()
    counts = {row["status"]: row["n"] for row in rows}
    uploaded = sum(counts.values())
    approved = counts.get("approved", 0)
    return {
        "total": total,
        "pending": max(0, total - uploaded),
        "uploaded": counts.get("uploaded", 0),
        "approved": approved,
        "rejected": counts.get("rejected", 0),
        "ready_to_export": approved,
        "categories": [dict(row) for row in categories],
    }


def upsert_sample(
    db_path: Path,
    *,
    formula_id: str,
    image_id: str,
    writer_id: str,
    notes: str = "",
    capture_meta: dict | None = None,
) -> tuple[dict, str | None]:
    """Attach or replace the single photo for a formula. Returns old image id."""
    stamp = now()
    meta = json.dumps(capture_meta or {}, ensure_ascii=False, sort_keys=True)
    with transaction(db_path) as connection:
        if connection.execute(
            "SELECT 1 FROM photo_formulas WHERE id = ?", (formula_id,)
        ).fetchone() is None:
            raise KeyError(formula_id)
        old = connection.execute(
            "SELECT id, image_id FROM photo_samples WHERE formula_id = ?", (formula_id,)
        ).fetchone()
        if old is None:
            sample_id = f"sample-{uuid.uuid4()}"
            connection.execute(
                "INSERT INTO photo_samples(id, formula_id, image_id, writer_id, status, "
                "notes, capture_meta_json, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
                (sample_id, formula_id, image_id, writer_id, "uploaded", notes, meta, stamp, stamp),
            )
            old_image_id = None
        else:
            sample_id = old["id"]
            connection.execute(
                "UPDATE photo_samples SET image_id = ?, writer_id = ?, status = 'uploaded', "
                "notes = ?, capture_meta_json = ?, updated_at = ? WHERE id = ?",
                (image_id, writer_id, notes, meta, stamp, sample_id),
            )
            old_image_id = old["image_id"]
    sample = _sample(db_path, sample_id)
    if sample is None:
        raise RuntimeError("sample disappeared after upsert")
    return sample, old_image_id


def _sample(db_path: Path, sample_id: str) -> dict | None:
    with reader(db_path) as connection:
        row = connection.execute(
            "SELECT * FROM photo_samples WHERE id = ?", (sample_id,)
        ).fetchone()
    if row is None:
        return None
    result = dict(row)
    result["capture_meta"] = _decode_meta(result.pop("capture_meta_json"))
    return result


def update_sample(
    db_path: Path,
    sample_id: str,
    *,
    writer_id: str | None = None,
    status: str | None = None,
    notes: str | None = None,
    capture_meta: dict | None = None,
) -> dict | None:
    if status is not None and status not in SAMPLE_STATUSES:
        raise ValueError(f"Unknown sample status: {status}")
    fields, params = [], []
    if writer_id is not None:
        fields.append("writer_id = ?")
        params.append(writer_id)
    if status is not None:
        fields.append("status = ?")
        params.append(status)
    if notes is not None:
        fields.append("notes = ?")
        params.append(notes)
    if capture_meta is not None:
        fields.append("capture_meta_json = ?")
        params.append(json.dumps(capture_meta, ensure_ascii=False, sort_keys=True))
    if not fields:
        return _sample(db_path, sample_id)
    fields.append("updated_at = ?")
    params.append(now())
    with transaction(db_path) as connection:
        cursor = connection.execute(
            f"UPDATE photo_samples SET {', '.join(fields)} WHERE id = ?",
            (*params, sample_id),
        )
        if cursor.rowcount == 0:
            return None
    return _sample(db_path, sample_id)


def delete_sample(db_path: Path, sample_id: str) -> str | None:
    with transaction(db_path) as connection:
        row = connection.execute(
            "SELECT image_id FROM photo_samples WHERE id = ?", (sample_id,)
        ).fetchone()
        if row is None:
            return None
        connection.execute("DELETE FROM photo_samples WHERE id = ?", (sample_id,))
        return row["image_id"]


def _cosine_basis() -> list[list[float]]:
    # Matches src/cogniverse/data/prepare.py: an 8x32 DCT basis.
    samples = [index + 0.5 for index in range(32)]
    basis = [
        [math.cos(math.pi * row * sample / 32) for sample in samples]
        for row in range(8)
    ]
    for index in range(32):
        basis[0][index] /= math.sqrt(2)
    return basis


_DCT = _cosine_basis()


def _phash(image: Image.Image) -> str:
    gray = image.convert("L").resize((32, 32), Image.Resampling.LANCZOS)
    # pixels[y][x], matching the numpy array in src/cogniverse/data/prepare.py.
    pixels = [[float(gray.getpixel((x, y))) for x in range(32)] for y in range(32)]
    # DCT (8x32) @ pixels (32x32) @ DCT.T (32x8)
    temp = [
        [sum(_DCT[r][y] * pixels[y][x] for y in range(32)) for x in range(32)]
        for r in range(8)
    ]
    coeffs = [
        sum(temp[r][x] * _DCT[c][x] for x in range(32))
        for r in range(8)
        for c in range(8)
    ]
    ordered = sorted(coeffs[1:])
    middle = len(ordered) // 2
    threshold = ordered[middle]
    bits = "".join("1" if value > threshold else "0" for value in coeffs)
    return f"{int(bits, 2):016x}"


def _pixel_sha(image: Image.Image) -> str:
    return sha256(
        f"{image.mode}:{image.width}x{image.height}\0".encode() + image.tobytes()
    ).hexdigest()


def export_manifest(
    db_path: Path,
    *,
    image_dir: Path,
    data_root: Path,
    overwrite: bool = False,
) -> dict:
    """Freeze approved annotations into a separate photo_test manifest."""
    manifest_path = data_root / "manifests" / "photo_test.jsonl"
    if manifest_path.exists() and manifest_path.stat().st_size and not overwrite:
        raise FileExistsError("photo_test manifest already exists; pass overwrite=true")

    with reader(db_path) as connection:
        rows = connection.execute(
            "SELECT f.id AS formula_id, f.seq, f.latex_raw, f.latex_target, f.category, "
            "f.tags_json, s.id AS sample_id, s.image_id, s.writer_id, s.status, "
            "i.storage_key, i.width, i.height, i.sha256 AS image_sha256 "
            "FROM photo_formulas f JOIN photo_samples s ON s.formula_id = f.id "
            "JOIN images i ON i.id = s.image_id "
            "WHERE s.status = 'approved' ORDER BY f.seq"
        ).fetchall()
    if not rows:
        raise ValueError("no approved photo samples to export")
    missing_writer = [row["formula_id"] for row in rows if not (row["writer_id"] or "").strip()]
    if missing_writer:
        raise ValueError(f"approved samples missing writer_id: {', '.join(missing_writer[:5])}")

    image_dir = image_dir.resolve()
    image_root = data_root / "processed" / "images" / "photo_test"
    image_root.mkdir(parents=True, exist_ok=True)
    records = []
    writer_counts: Counter[str] = Counter()
    for row in rows:
        sample_id = f"photo_test_{row['seq']:04d}"
        source = image_dir / row["storage_key"]
        if not source.is_file():
            raise FileNotFoundError(source)
        target = image_root / f"{sample_id}.png"
        shutil.copyfile(source, target)
        with Image.open(target) as opened:
            image = opened.convert("RGB")
            if image.size != (row["width"], row["height"]):
                raise ValueError(f"stored image size changed for {sample_id}")
            pixel_sha = _pixel_sha(image)
            phash = _phash(image)
        tags = _decode_tags(row["tags_json"])
        records.append(
            {
                "sample_id": sample_id,
                "source": "photo_test",
                "source_id": row["formula_id"],
                "split": "photo_test",
                "image_path": target.relative_to(data_root).as_posix(),
                "latex_raw": row["latex_raw"],
                "latex_target": row["latex_target"],
                "width": row["width"],
                "height": row["height"],
                "sha256": sha256_file(target),
                "pixel_sha256": pixel_sha,
                "phash": phash,
                "group_id": f"writer:{row['writer_id']}",
                "writer_id": row["writer_id"],
                "tags": tags,
                "token_count": len(analyze_latex(row["latex_raw"]).tokens),
            }
        )
        writer_counts[row["writer_id"]] += 1

    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = manifest_path.with_suffix(".jsonl.tmp")
    write_jsonl(temporary, records)
    temporary.replace(manifest_path)
    manifest_sha = sha256_file(manifest_path)
    fingerprint_payload = {
        "schema": "cogniverse-photo-test-v1",
        "contract": "photo-test-manifest-v1",
        "manifest": "manifests/photo_test.jsonl",
        "manifest_sha256": manifest_sha,
        "count": len(records),
        "writers": dict(sorted(writer_counts.items())),
        "created_at": now(),
    }
    fingerprint = fingerprint_payload | {
        "sha256": sha256(
            json.dumps(fingerprint_payload, sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest()
    }
    (data_root / "photo_test").mkdir(parents=True, exist_ok=True)
    write_json(data_root / "photo_test" / "fingerprint.json", fingerprint)
    return {
        "manifest": str(manifest_path.relative_to(data_root)),
        "manifest_sha256": manifest_sha,
        "fingerprint": fingerprint,
        "count": len(records),
        "writers": dict(sorted(writer_counts.items())),
        "images_dir": str(image_root.relative_to(data_root)),
    }
