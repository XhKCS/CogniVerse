# P4 vs P6 prompt A/B smoke

Protocol:

- Base model: `Qwen/Qwen3-VL-4B-Instruct`, revision `ebb281ec…`, no adapter.
- Data: `cv_bundle/manifests/dev_prompt.jsonl.gz`, 16 samples stratified by gold
  token length (1–75 tokens), mapped to the repository's processed train images.
  This is a development prompt set, not an official test set.
- Preprocessing: `min_pixels=65536`, `max_pixels=262144`, RGB.
- Decoding: greedy, `max_new_tokens=96`, batch 4, CPU BF16 (GPU was fully used
  by the live three-model demo).
- Comparison: normalized exact match using the repository's `latex-v1`
  normalizer (`cogniverse.common.latex.analyze_latex`).

Result:

| item | count |
| --- | ---: |
| n | 16 |
| P4 exact | 9 |
| P6 exact | 9 |
| P4 only correct | 0 |
| P6 only correct | 0 |
| both correct | 9 |
| neither correct | 7 |

Raw outputs were identical on 13/16 samples. P6 removed a `$...$` wrapper on
2 samples, but the repository normalizer unwraps both, so the metric is
unchanged; on 1 long sample P6 changed `P` to `p` and both were wrong. After
normalization 15/16 outputs are identical. No sample favored P6 on exact match.

Conclusion at the time: this controlled smoke did **not** support replacing the
frozen Phase 3 four-line prompt with P6. The teammate's dev200 prompt study is
not included in the bundle (only the claim that P6 won), and their official-test
numbers use a different split and set, so they cannot override the frozen
Phase 3 prompt.

**2026-12-03 update:** the user explicitly requested that zero-shot also use
P6, so `configs/vlm_zero.yaml` now uses P6. This smoke remains as evidence that
the switch is a product/consistency decision, not a measured improvement.
Phase 3's val884 result is still historical P4 data and has not been rerun.
See ADR 009.

Files: `result.json`, `run.log`.
