# E5 synthetic degradation: paired summary

Same 200 test2019 source formulas; each condition is a repeated measure.
Delta = condition Norm-EM − clean Norm-EM (percentage points).

| Model | Condition | Norm-EM | Δ pp | 95% CI | SER | Failure | Worsened/improved |
| --- | --- | ---: | ---: | --- | ---: | ---: | --- |
| M1 BTTR | clean | 25.50% | +0.00 | [+0.0, +0.0] | 0.2423 | 5.0% | 0/0 |
| M1 BTTR | blur-L | 21.50% | -4.00 | [-8.5, +0.0] | 0.3770 | 5.0% | 14/6 |
| M1 BTTR | blur-H | 3.50% | -22.00 | [-28.0, -16.5] | 0.8503 | 6.0% | 44/0 |
| M1 BTTR | rot-L | 26.00% | +0.50 | [-2.5, +3.5] | 0.2532 | 6.5% | 5/6 |
| M1 BTTR | rot-H | 25.00% | -0.50 | [-5.0, +4.0] | 0.2684 | 7.5% | 10/9 |
| M1 BTTR | illum-L | 25.00% | -0.50 | [-4.0, +3.0] | 0.2564 | 6.5% | 7/6 |
| M1 BTTR | illum-H | 6.50% | -19.00 | [-25.0, -13.5] | 0.5162 | 4.0% | 39/1 |
| M2 Qwen zero-shot | clean | 54.00% | +0.00 | [+0.0, +0.0] | 0.1300 | 0.5% | 0/0 |
| M2 Qwen zero-shot | blur-L | 57.00% | +3.00 | [-1.0, +7.5] | 0.0890 | 0.0% | 6/12 |
| M2 Qwen zero-shot | blur-H | 56.50% | +2.50 | [-2.5, +7.5] | 0.0828 | 0.0% | 10/15 |
| M2 Qwen zero-shot | rot-L | 55.00% | +1.00 | [-4.0, +6.0] | 0.1003 | 0.0% | 11/13 |
| M2 Qwen zero-shot | rot-H | 54.00% | +0.00 | [-4.5, +4.5] | 0.0901 | 0.0% | 11/11 |
| M2 Qwen zero-shot | illum-L | 55.50% | +1.50 | [-1.5, +4.5] | 0.0955 | 0.0% | 3/6 |
| M2 Qwen zero-shot | illum-H | 53.00% | -1.00 | [-4.5, +2.5] | 0.0955 | 0.0% | 7/5 |
| M3 Qwen LoRA | clean | 65.50% | +0.00 | [+0.0, +0.0] | 0.0712 | 0.5% | 0/0 |
| M3 Qwen LoRA | blur-L | 65.00% | -0.50 | [-3.5, +2.5] | 0.0679 | 0.0% | 6/5 |
| M3 Qwen LoRA | blur-H | 66.00% | +0.50 | [-3.5, +4.5] | 0.0745 | 0.0% | 8/9 |
| M3 Qwen LoRA | rot-L | 66.50% | +1.00 | [-3.0, +5.0] | 0.0814 | 0.0% | 7/9 |
| M3 Qwen LoRA | rot-H | 68.00% | +2.50 | [-1.5, +7.0] | 0.0654 | 0.0% | 7/12 |
| M3 Qwen LoRA | illum-L | 67.00% | +1.50 | [-1.5, +4.5] | 0.0705 | 0.0% | 3/6 |
| M3 Qwen LoRA | illum-H | 64.00% | -1.50 | [-5.0, +2.0] | 0.0745 | 0.5% | 8/5 |

Adapter overlap: qwen3vl_lora=0/200
