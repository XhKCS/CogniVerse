from time import sleep

from PIL import Image

from cogniverse.common.schemas import InferenceOptions, RecognitionResult
from cogniverse.evaluation.runner import (
    predict_one,
    restore_record_boundary,
    select_samples,
)


class RecordingAdapter:
    def __init__(self, delay=0):
        self.delay = delay
        self.received = []

    def recognize(self, image, *, options):
        self.received.append((image, options))
        if self.delay:
            sleep(self.delay)
        return RecognitionResult("bttr", "fixture-only", "ok", "y")


def test_runner_passes_image_only_and_keeps_failed_sample(tmp_path, make_sample):
    row = make_sample()
    plan = {"run_id": "fixture", "model_revision": "fixture-only"}
    options = InferenceOptions("bttr", "smoke", 0.05)
    adapter = RecordingAdapter()
    report = predict_one(adapter, options, row, tmp_path, plan)
    assert isinstance(adapter.received[0][0], Image.Image)
    assert adapter.received[0][1] == options
    assert report.raw_output == "y" and report.sample_id == row.sample_id
    timed = predict_one(RecordingAdapter(delay=0.2), options, row, tmp_path, plan)
    assert timed.sample_id == row.sample_id and timed.status == "timeout"
    (tmp_path / row.image_path).write_bytes(b"broken")
    failed = predict_one(adapter, options, row, tmp_path, plan)
    assert failed.status == "invalid" and failed.error_code == "INVALID_IMAGE"
    assert select_samples([row], [row.sample_id], None) == [row]


def test_interrupted_line_is_recoverable(tmp_path):
    data = tmp_path / "predictions.jsonl"
    complete = b'{"sample_id":"first"}\n'
    data.write_bytes(complete + b'{"sample_id":')
    restore_record_boundary(data)
    assert data.read_bytes() == complete
    assert (
        next(iter(tmp_path.glob("interrupted-tail-*.bin"))).read_bytes()
        == b'{"sample_id":'
    )
    data.write_bytes(complete.rstrip())
    restore_record_boundary(data)
    assert data.read_bytes() == complete
