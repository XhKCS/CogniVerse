"""Lightning 2 wrapper around the pinned upstream ``LitBTTR``.

The network, bidirectional target construction, cross-entropy, Adadelta
optimizer, ReduceLROnPlateau factor and beam-search implementation are inherited
unchanged.  This subclass only:

* moves the upstream ``Batch`` dataclass to the device,
* replaces the checkpoint monitor with project Norm-EM over the internal val
  split (upstream monitors lexical token exact match on a test-year split),
* keeps ``last.ckpt`` semantics usable for training recovery.

Checkpoint hyperparameters stay identical to ``LitBTTR`` so the validated
inference adapter can keep calling ``LitBTTR.load_from_checkpoint``.
"""

from __future__ import annotations

import torch
from bttr.datamodule import vocab
from bttr.lit_bttr import LitBTTR
from bttr.utils import ce_loss, to_bi_tgt_out
from torch import Tensor, optim

from cogniverse.common.latex import analyze_latex


class CogniVerseBTTR(LitBTTR):
    """Upstream BTTR module with internal-val Norm-EM monitoring."""

    def __init__(
        self,
        d_model: int,
        growth_rate: int,
        num_layers: int,
        nhead: int,
        num_decoder_layers: int,
        dim_feedforward: int,
        dropout: float,
        beam_size: int,
        max_len: int,
        alpha: float,
        learning_rate: float,
        patience: int,
    ) -> None:
        super().__init__(
            d_model=d_model,
            growth_rate=growth_rate,
            num_layers=num_layers,
            nhead=nhead,
            num_decoder_layers=num_decoder_layers,
            dim_feedforward=dim_feedforward,
            dropout=dropout,
            beam_size=beam_size,
            max_len=max_len,
            alpha=alpha,
            learning_rate=learning_rate,
            patience=patience,
        )
        # Set by the training entry; deliberately not hyperparameters so that
        # ``LitBTTR.load_from_checkpoint`` remains compatible.
        self.targets: dict[str, tuple[str, ...]] = {}
        self.monitor_metric = "val_norm_em"
        self.scheduler_patience = patience
        # Lightning steps an epoch scheduler when (epoch + 1) % frequency == 0.
        # Match the validation cadence so the monitored metric always exists.
        self.scheduler_frequency = 1
        self.val_beam_size = beam_size
        self.val_max_len = max_len

    def transfer_batch_to_device(self, batch, device, dataloader_idx):
        return batch.to(device)

    def training_step(self, batch, batch_idx: int) -> Tensor:
        tgt, out = to_bi_tgt_out(batch.indices, self.device)
        out_hat = self(batch.imgs, batch.mask, tgt)
        loss = ce_loss(out_hat, out)
        self.log(
            "train_loss",
            loss,
            on_step=False,
            on_epoch=True,
            sync_dist=True,
            batch_size=len(batch),
        )
        return loss

    def validation_step(self, batch, batch_idx: int) -> None:
        tgt, out = to_bi_tgt_out(batch.indices, self.device)
        out_hat = self(batch.imgs, batch.mask, tgt)
        loss = ce_loss(out_hat, out)
        self.log(
            "val_loss",
            loss,
            on_step=False,
            on_epoch=True,
            prog_bar=True,
            sync_dist=True,
            batch_size=len(batch),
        )

        hypotheses = self.bttr.beam_search(
            batch.imgs,
            batch.mask,
            self.val_beam_size,
            self.val_max_len,
        )
        best = max(
            hypotheses, key=lambda hyp: hyp.score / len(hyp) ** self.hparams.alpha
        )
        sample_id = batch.img_bases[0]
        raw = vocab.indices2label(best.seq)
        analyzed = analyze_latex(raw)
        gold = self.targets.get(sample_id)
        if gold is None:
            raise KeyError(f"No gold target supplied for validation sample {sample_id}")
        norm_match = analyzed.error is None and analyzed.tokens == gold
        token_match = list(best.seq) == list(batch.indices[0])
        capped = len(best.seq) >= self.val_max_len

        self.log(
            "val_norm_em",
            torch.tensor(float(norm_match), device=self.device),
            on_step=False,
            on_epoch=True,
            prog_bar=True,
            sync_dist=True,
            batch_size=len(batch),
        )
        self.log(
            "val_exp_rate",
            torch.tensor(float(token_match), device=self.device),
            on_step=False,
            on_epoch=True,
            prog_bar=False,
            sync_dist=True,
            batch_size=len(batch),
        )
        self.log(
            "val_decode_capped",
            torch.tensor(float(capped), device=self.device),
            on_step=False,
            on_epoch=True,
            prog_bar=False,
            sync_dist=True,
            batch_size=len(batch),
        )

    def configure_optimizers(self):
        # Identical optimizer and scheduler hyperparameters to upstream.
        optimizer = optim.Adadelta(
            self.parameters(),
            lr=self.hparams.learning_rate,
            eps=1e-6,
            weight_decay=1e-4,
        )
        reduce_scheduler = optim.lr_scheduler.ReduceLROnPlateau(
            optimizer,
            mode="max",
            factor=0.1,
            patience=self.scheduler_patience,
        )
        return {
            "optimizer": optimizer,
            "lr_scheduler": {
                "scheduler": reduce_scheduler,
                "monitor": self.monitor_metric,
                "interval": "epoch",
                "frequency": self.scheduler_frequency,
                "strict": True,
            },
        }
