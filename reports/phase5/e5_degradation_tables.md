# E5 degradation tables

## Condition x model (Norm-EM, delta vs clean in pp)

| Condition | M1 BTTR | Δ | M2 Qwen zero-shot | Δ | M3 Qwen LoRA | Δ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| clean | 25.50% | +0.00 | 54.00% | +0.00 | 65.50% | +0.00 |
| blur-L | 21.50% | -4.00 | 57.00% | +3.00 | 65.00% | -0.50 |
| blur-H | 3.50% | -22.00 | 56.50% | +2.50 | 66.00% | +0.50 |
| rot-L | 26.00% | +0.50 | 55.00% | +1.00 | 66.50% | +1.00 |
| rot-H | 25.00% | -0.50 | 54.00% | +0.00 | 68.00% | +2.50 |
| illum-L | 25.00% | -0.50 | 55.50% | +1.50 | 67.00% | +1.50 |
| illum-H | 6.50% | -19.00 | 53.00% | -1.00 | 64.00% | -1.50 |

## Paired deltas with 95% CI

| Model | Condition | Δ Norm-EM (pp) | 95% CI | Retention | SER | Failure | Clean-correct → wrong |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: |
| M1 BTTR | clean | +0.00 | [+0.0, +0.0] | 100.0% | 0.2423 | 5.0% | 0/51 (0.0%) |
| M1 BTTR | blur-L | -4.00 | [-8.5, +0.0] | 84.3% | 0.3770 | 5.0% | 14/51 (27.5%) |
| M1 BTTR | blur-H | -22.00 | [-28.0, -16.5] | 13.7% | 0.8503 | 6.0% | 44/51 (86.3%) |
| M1 BTTR | rot-L | +0.50 | [-2.5, +3.5] | 102.0% | 0.2532 | 6.5% | 5/51 (9.8%) |
| M1 BTTR | rot-H | -0.50 | [-5.0, +4.0] | 98.0% | 0.2684 | 7.5% | 10/51 (19.6%) |
| M1 BTTR | illum-L | -0.50 | [-4.0, +3.0] | 98.0% | 0.2564 | 6.5% | 7/51 (13.7%) |
| M1 BTTR | illum-H | -19.00 | [-25.0, -13.5] | 25.5% | 0.5162 | 4.0% | 39/51 (76.5%) |
| M2 Qwen zero-shot | clean | +0.00 | [+0.0, +0.0] | 100.0% | 0.1300 | 0.5% | 0/108 (0.0%) |
| M2 Qwen zero-shot | blur-L | +3.00 | [-1.0, +7.5] | 105.6% | 0.0890 | 0.0% | 6/108 (5.6%) |
| M2 Qwen zero-shot | blur-H | +2.50 | [-2.5, +7.5] | 104.6% | 0.0828 | 0.0% | 10/108 (9.3%) |
| M2 Qwen zero-shot | rot-L | +1.00 | [-4.0, +6.0] | 101.9% | 0.1003 | 0.0% | 11/108 (10.2%) |
| M2 Qwen zero-shot | rot-H | +0.00 | [-4.5, +4.5] | 100.0% | 0.0901 | 0.0% | 11/108 (10.2%) |
| M2 Qwen zero-shot | illum-L | +1.50 | [-1.5, +4.5] | 102.8% | 0.0955 | 0.0% | 3/108 (2.8%) |
| M2 Qwen zero-shot | illum-H | -1.00 | [-4.5, +2.5] | 98.1% | 0.0955 | 0.0% | 7/108 (6.5%) |
| M3 Qwen LoRA | clean | +0.00 | [+0.0, +0.0] | 100.0% | 0.0712 | 0.5% | 0/131 (0.0%) |
| M3 Qwen LoRA | blur-L | -0.50 | [-3.5, +2.5] | 99.2% | 0.0679 | 0.0% | 6/131 (4.6%) |
| M3 Qwen LoRA | blur-H | +0.50 | [-3.5, +4.5] | 100.8% | 0.0745 | 0.0% | 8/131 (6.1%) |
| M3 Qwen LoRA | rot-L | +1.00 | [-3.0, +5.0] | 101.5% | 0.0814 | 0.0% | 7/131 (5.3%) |
| M3 Qwen LoRA | rot-H | +2.50 | [-1.5, +7.0] | 103.8% | 0.0654 | 0.0% | 7/131 (5.3%) |
| M3 Qwen LoRA | illum-L | +1.50 | [-1.5, +4.5] | 102.3% | 0.0705 | 0.0% | 3/131 (2.3%) |
| M3 Qwen LoRA | illum-H | -1.50 | [-5.0, +2.0] | 97.7% | 0.0745 | 0.5% | 8/131 (6.1%) |

## Mean degradation drop by primary structure

| Structure | N | M1 BTTR clean | Δ | M2 Qwen zero-shot clean | Δ | M3 Qwen LoRA clean | Δ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| integral_sum | 23 | 17.4% | -5.1 | 26.1% | +3.6 | 47.8% | +0.0 |
| root | 32 | 31.2% | -12.0 | 59.4% | +3.1 | 71.9% | +0.5 |
| fraction | 39 | 28.2% | -9.0 | 51.3% | -3.0 | 56.4% | +7.3 |
| superscript | 35 | 20.0% | -2.9 | 51.4% | +1.0 | 51.4% | +0.5 |
| subscript | 18 | 33.3% | -12.0 | 44.4% | +0.9 | 83.3% | -4.6 |
| plain | 53 | 24.5% | -6.6 | 69.8% | +2.2 | 79.2% | -2.2 |

## Failure codes

| Model | Condition | Failure codes |
| --- | --- | --- |
| M1 BTTR | clean | RENDER_SYNTAX=1, UNBALANCED_BRACES=9 |
| M1 BTTR | blur-L | UNBALANCED_BRACES=10 |
| M1 BTTR | blur-H | UNBALANCED_BRACES=12 |
| M1 BTTR | rot-L | UNBALANCED_BRACES=13 |
| M1 BTTR | rot-H | RENDER_SYNTAX=1, UNBALANCED_BRACES=14 |
| M1 BTTR | illum-L | RENDER_SYNTAX=2, UNBALANCED_BRACES=11 |
| M1 BTTR | illum-H | UNBALANCED_BRACES=8 |
| M2 Qwen zero-shot | clean | TRUNCATED=1 |
| M2 Qwen zero-shot | blur-L | — |
| M2 Qwen zero-shot | blur-H | — |
| M2 Qwen zero-shot | rot-L | — |
| M2 Qwen zero-shot | rot-H | — |
| M2 Qwen zero-shot | illum-L | — |
| M2 Qwen zero-shot | illum-H | — |
| M3 Qwen LoRA | clean | UNBALANCED_BRACES=1 |
| M3 Qwen LoRA | blur-L | — |
| M3 Qwen LoRA | blur-H | — |
| M3 Qwen LoRA | rot-L | — |
| M3 Qwen LoRA | rot-H | — |
| M3 Qwen LoRA | illum-L | — |
| M3 Qwen LoRA | illum-H | UNBALANCED_BRACES=1 |
