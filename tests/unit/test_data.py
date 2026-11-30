import io
from dataclasses import asdict
from zipfile import ZipFile

import pytest
from PIL import Image

from cogniverse.common.files import write_jsonl
from cogniverse.data.manifest import load_image, read_manifest
from cogniverse.data.prepare import read_images, validate_zip
from cogniverse.data.sft import check_sft, export_sft
from cogniverse.data.splits import (
    near_matches,
    resolve_exact,
    split_train,
    train_subset,
)


def test_group_split_and_subset_are_reproducible(make_sample):
    rows = [
        make_sample(f"s{index}", raw="x" * (1 + index % 12), group_id=f"g{index // 2}")
        for index in range(80)
    ]
    train, val = split_train(rows, 42)
    again_train, again_val = split_train(list(reversed(rows)), 42)
    assert {x.sample_id for x in val} == {x.sample_id for x in again_val}
    assert {x.sample_id for x in train} == {x.sample_id for x in again_train}
    assert not {x.group_id for x in train} & {x.group_id for x in val}
    assert train_subset(train, 42) == train_subset(again_train, 42)
    assert len(train_subset(train, 42)) == round(len(train) / 4)


def test_exact_conflicts_keep_test_and_connect_training_groups(make_sample):
    impact = make_sample("repeat", source_id="joined")
    held_out = make_sample("official", split="test2014", source_id="joined")
    train = make_sample("first", group_id="writer_a")
    duplicate = make_sample(
        "second", group_id="writer_b", pixel_sha256=train.pixel_sha256
    )
    unrelated = make_sample("other", group_id="writer_b")
    kept, conflicts = resolve_exact([impact, held_out, train, duplicate, unrelated])
    assert impact.sample_id not in {row.sample_id for row in kept}
    assert any(row.sample_id == held_out.sample_id for row in kept)
    assert {row.group_id for row in kept if row.split == "train"} == {"writer_a"}
    assert any(conflict["decision"] == "exclude_train" for conflict in conflicts)


def test_near_matches_only_cross_split_and_within_radius(make_sample):
    a = make_sample("a", phash="0000000000000000")
    b = make_sample("b", phash="000000000000000f", split="val")
    c = make_sample("c", phash="0000000000ffffff", split="val")
    d = make_sample("d", phash="0000000000000000")
    pairs = near_matches([a, b, c, d])
    assert [(p["sample_ids"], p["distance"]) for p in pairs] == [
        (["a", "b"], 4),
        (["b", "d"], 4),
    ]


def test_bad_image_is_logged_without_extraction(tmp_path):
    raw = io.BytesIO()
    Image.new("L", (4, 3), 0).save(raw, "BMP")
    source = tmp_path / "input.zip"
    with ZipFile(source, "w") as z:
        for folder in ("train", "2014", "2016", "2019"):
            z.writestr(f"{folder}/caption.txt", "bad x\ngood x\n")
            z.writestr(f"{folder}/bad.bmp", b"broken")
            z.writestr(f"{folder}/good.bmp", raw.getvalue())
    rows, malformed = read_images(source, tmp_path / "stage", {}, {"x"})
    assert len(rows) == len(malformed) == 4
    assert all(record["source_id"] == "bad" for record in malformed)


def test_zip_traversal_is_rejected(tmp_path):
    file = tmp_path / "unsafe.zip"
    with ZipFile(file, "w") as z:
        z.writestr("../outside.bmp", "unsafe")
    with ZipFile(file) as z, pytest.raises(ValueError, match="Unsafe"):
        validate_zip(z)
    assert not (tmp_path.parent / "outside.bmp").exists()


def test_manifest_checks_hash_and_duplicates(tmp_path, make_sample):
    row = make_sample()
    manifest = tmp_path / "train.jsonl"
    write_jsonl(manifest, [asdict(row)])
    assert read_manifest(manifest, "train") == [row]
    assert load_image(tmp_path, row).size == (4, 3)
    (tmp_path / row.image_path).write_bytes(b"broken")
    with pytest.raises(ValueError, match="SHA256"):
        load_image(tmp_path, row)
    write_jsonl(manifest, [asdict(row), asdict(row)])
    with pytest.raises(ValueError, match="duplicate"):
        read_manifest(manifest, "train")


def test_sft_json_escapes_latex_and_excludes_tests(tmp_path, make_sample):
    train = make_sample("train", r"\frac{x}{y}")
    val = make_sample("val", r"\sin x", split="val")
    test = make_sample("test", split="test2014")
    batches = {"train": [train], "val": [val], "train25": [train], "test2014": [test]}
    export_sft(tmp_path, batches, "Transcribe")
    assert r"\\frac{x}{y}" in (tmp_path / "sft/crohme_train.json").read_text()
    assert "test" not in (tmp_path / "sft/dataset_info.json").read_text()
    with pytest.raises(ValueError, match="split"):
        check_sft(tmp_path, dict(batches, train=[test]), "Transcribe")


def test_prepare_reuses_identical_partial_publish_and_refuses_tampering(tmp_path):
    from cogniverse.data.prepare import OUTPUTS, publish_dataset

    root = tmp_path / "data"
    stage = tmp_path / "stage"
    root.mkdir()
    stage.mkdir()
    for name in OUTPUTS[:-1]:
        path = stage / name
        path.mkdir()
        (path / "sample").write_text(name)
    (stage / OUTPUTS[-1]).write_text("fingerprint")
    (root / "manifests").mkdir()
    (root / "manifests" / "sample").write_text("manifests")
    publish_dataset(root, stage)
    assert (root / OUTPUTS[-1]).read_text() == "fingerprint"
    assert (root / "processed" / "sample").read_text() == "processed"
    for name in OUTPUTS[:-1]:
        path = stage / name
        path.mkdir(exist_ok=True)
        (path / "sample").write_text(name)
    (stage / OUTPUTS[-1]).write_text("fingerprint")
    (root / "manifests" / "sample").write_text("changed")
    with pytest.raises(ValueError, match="differs.*manifests"):
        publish_dataset(root, stage)
    assert (root / "manifests" / "sample").read_text() == "changed"
