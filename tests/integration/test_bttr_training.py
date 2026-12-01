import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("bttr")
pytest.importorskip("pytorch_lightning")

from bttr.utils import ce_loss, to_bi_tgt_out
from PIL import Image
from torch import optim

from cogniverse.training.bttr_data import (
    BTTRBatchSampler,
    collate_bttr,
    to_bttr_tensor,
)
from cogniverse.training.bttr_module import CogniVerseBTTR


def test_to_bttr_tensor_inverts_polarity():
    image = Image.new("L", (4, 3), 255)
    image.putpixel((0, 0), 0)
    tensor = to_bttr_tensor(image)
    assert tensor.shape == (1, 3, 4)
    assert tensor[0, 0, 0] == 1  # black ink -> one (bright stroke)
    assert tensor[0, 0, 1] == 0  # white paper -> zero (dark background)


def test_collate_pads_with_zero_and_marks_true_mask():
    first = torch.ones(1, 3, 4)
    second = torch.ones(1, 2, 6)
    batch = collate_bttr(
        [
            {"sample_id": "a", "image": first, "tokens": (3, 4)},
            {"sample_id": "b", "image": second, "tokens": (5,)},
        ]
    )
    assert batch.imgs.shape == (2, 1, 3, 6)
    assert batch.img_bases == ["a", "b"]
    assert batch.indices == [[3, 4], [5]]
    assert not bool(batch.mask[0, 2, 3])  # first image is 3x4: last column valid
    assert bool(batch.mask[0, 2, 5])  # padded column
    assert bool(batch.mask[1, 2, 0])  # second image is 2x6: third row padded
    assert float(batch.imgs[1, 0, 2, 0]) == 0


def test_batch_sampler_covers_all_and_changes_order_by_epoch():
    dims = [(50 + index % 7, 60 + index % 5) for index in range(20)]
    sampler = BTTRBatchSampler(
        dims, seed=1, max_batch_size=4, max_padded_pixels=100_000
    )
    orders = []
    for epoch in (0, 1):
        sampler.set_epoch(epoch)
        batches = list(sampler)
        flat = sorted(index for batch in batches for index in batch)
        assert flat == list(range(20))
        orders.append(tuple(tuple(batch) for batch in batches))
    assert orders[0] != orders[1]


def test_module_uses_adadelta_and_norm_em_scheduler_and_backpropagates():
    model = CogniVerseBTTR(
        d_model=32,
        growth_rate=8,
        num_layers=2,
        nhead=4,
        num_decoder_layers=1,
        dim_feedforward=64,
        dropout=0.0,
        beam_size=2,
        max_len=8,
        alpha=1.0,
        learning_rate=1.0,
        patience=2,
    )
    model.scheduler_frequency = 2
    configuration = model.configure_optimizers()
    assert isinstance(configuration["optimizer"], optim.Adadelta)
    assert configuration["optimizer"].defaults["lr"] == 1.0
    assert configuration["optimizer"].defaults["eps"] == 1e-6
    assert configuration["optimizer"].defaults["weight_decay"] == 1e-4
    scheduler = configuration["lr_scheduler"]
    assert scheduler["monitor"] == "val_norm_em"
    assert scheduler["frequency"] == 2
    assert scheduler["scheduler"].factor == 0.1

    images = torch.rand(2, 1, 64, 128)
    mask = torch.zeros(2, 64, 128, dtype=torch.bool)
    tgt, out = to_bi_tgt_out([[3, 4, 5], [6, 7]], "cpu")
    logits = model(images, mask, tgt)
    loss = ce_loss(logits, out)
    loss.backward()
    assert logits.shape[0] == 4
    assert torch.isfinite(loss)
