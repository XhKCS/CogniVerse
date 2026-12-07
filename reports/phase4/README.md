# Phase 4 integration evidence

This directory contains evidence for integrating the teammate's `cv_bundle` LoRA
adapter into this repository. It is **not** a benchmark run.

- `lora_cpu_load.log` — PEFT 0.18.1 loads the 0.21.0 adapter on CPU:
  4.4378B base parameters, 504 LoRA tensors, 33.030M LoRA parameters.
- `lora_cpu_infer.log` — one-image CPU generation smoke on
  `crohme_officialtrain_MfrDB1141.png`; output `2x+1=3`, GT `2x+1=3`.
  The sample is inside the adapter's training split, so this is only a wiring
  check, not a metric.
- `integration_check.json` — machine-readable summary of the above.
- `web_models_check.json` / `web-three-models.png` — early UI wiring check on
  8110 with no workers: the three model labels appear; console errors 0.
- `web-three-models-ready.png` — later screenshot with all three workers `ready`.
- `e2e-three-models.json` / `e2e-three-models-final.json` — two live 8110 E2E
  runs with all three workers `ready`: first BTTR 420.1 / zero 1666.8 / LoRA
  1784.5 ms, second 360.5 / 1591.2 / 1926.0 ms; both `completed`, note created
  with 3 formula items. One sample, not a benchmark.
- `e2e-p6-zero.json` — after switching zero-shot to P6 and restarting worker
  8012: three-model E2E `completed`; the sample's zero output still had a `$$`
  wrapper (backend normalizes it), so P6 is not a format guarantee.
- `zero-p6-check.json` — `65_daniel` output changed from P4's
  `$x = r \cos \theta$` to P6's bare `x = r \cos \theta`, confirming the
  restarted worker loaded the new prompt.
- `binarize_probe/` — BTTR photo preprocessing study: clean canonical 9/16
  before and after; synthetic photo 0/16 → 9/16 with background-normalized
  Otsu. Three real uploads still produce garbage; on one of them Qwen zero/LoRA
  produce the correct formula, so binarization is reasonable but insufficient.
  See ADR 010.
- `start_preflight.log` — historical preflight: `scripts/start_demo.sh`
  refused to start the LoRA worker with only 7.6 GiB free on GPU 0; no worker
  was launched. Later, after memory was freed, the three-model E2E ran.
- `prompt_ab/` — 16-sample base-model P4 vs P6 prompt A/B; tie 9/9. Initially
  this kept P4; on 2026-12-03 the user requested P6, so zero-shot now uses P6
  too. See ADR 009.
- `crop-zoom-result.json` / `web-crop-zoom.png` — browser test of the crop
  zoom/pan controls: 100%→150%→50%, pan changed scrollLeft 100→199, rectangle
  selection still works, console errors 0.
- `crop-zoom-select-result.json` / `web-crop-zoom-select.png` — selection at
  150% while panned: DOM normalized rectangle matches the expected coordinates
  within 4.8e-7; zoom/pan do not change crop coordinates. Reproduce with
  `scripts/check_web_crop_zoom.cjs`.
- `eval_json/` — the teammate's evaluation JSON (external evidence).

The adapter itself is at `checkpoints/qwen3vl_lora/phase4-cv-bundle/`. See
`docs/progress/phase4.md` and ADR 007 for the prompt/split caveats.

## Teammate BTTR seed7 (2026-12-07)

- `checkpoints/bttr/official-seed7/` — teammate checkpoint (SHA
  `1d5a08be…493f03`) and `run_meta.json`.
- `bttr_seed7_samples/` — four test photos from the bundle.
- `bttr_seed7_bundle/eval/` — external official-eval JSON.
- `e2e-four-models.json` — live four-model E2E; all four `ok`.
- `web-four-models.png` — four model labels ready.
- `web_seed7_*` / `partner_web_*` — per-photo comparison runs.
- `docs/progress/bttr_seed7.md`, `docs/decisions/011-bttr-seed7-integration.md`.
