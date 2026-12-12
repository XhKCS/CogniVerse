# photo_test 多行/矩阵诊断附录（可选，不进入 490 主测试）

## 为什么单列

检查原始 CROHME/BTTR 训练 manifest（7,951 条）：

- `matrix` 结构标签：**0**；
- 标签中出现 `\begin`：**0**；
- `cases`：**0**；
- `\\` / `\cr`：**0**；
- BTTR 官方词表没有 `\begin`、`\end`、`matrix`、`cases` 等 token。

也就是说，**BTTR 的训练分布是单行公式，从未见过矩阵/多行结构**。把多行公式放进
主 490 条，会让 BTTR 因词表和训练分布直接失败，不能公平比较“识别能力”；它测的是
“词表/架构边界”。因此主 490 条全部是单行公式。

如果报告需要展示能力边界，建议把下面 14 条单独作为 **diagnostic appendix**，用同一
拍摄流程、单独编号（D1–D14），单独报告，**不混入主 photo_test Norm-EM**。

## 可选诊断清单

| 编号 | LaTeX | 结构 |
| --- | --- | --- |
| D1 | `\begin{pmatrix}1&2\cr3&4\end{pmatrix}` | 2×2 矩阵 |
| D2 | `\begin{bmatrix}a&b\cr c&d\end{bmatrix}` | 方括号矩阵 |
| D3 | `\begin{vmatrix}1&2\cr3&4\end{vmatrix}=-2` | 行列式 |
| D4 | `\begin{pmatrix}1&2&3\cr4&5&6\cr7&8&9\end{pmatrix}` | 3×3 矩阵 |
| D5 | `\begin{bmatrix}1&2\cr3&4\end{bmatrix}^{-1}` | 矩阵逆 |
| D6 | `\begin{pmatrix}\cos\theta&-\sin\theta\cr\sin\theta&\cos\theta\end{pmatrix}` | 旋转矩阵 |
| D7 | `\begin{pmatrix}x\cr y\end{pmatrix}` | 列向量 |
| D8 | `\begin{bmatrix}a&b\cr c&d\end{bmatrix}\begin{bmatrix}x\cr y\end{bmatrix}` | 矩阵乘法 |
| D9 | `\begin{cases}x+y=3\cr x-y=1\end{cases}` | 二元方程组 |
| D10 | `\begin{cases}2x-y=3\cr x+2y=4\end{cases}` | 二元方程组 |
| D11 | `\begin{cases}x+y+z=6\cr x-y=0\cr y-z=1\end{cases}` | 三元方程组 |
| D12 | `\begin{cases}\frac{x}{2}+\frac{y}{3}=1\cr x-y=0\end{cases}` | 分式方程组 |
| D13 | `\begin{cases}x\ge0\cr y\ge0\end{cases}` | 不等式组 |
| D14 | `\begin{cases}x_1+x_2=1\cr x_1-x_2=0\end{cases}` | 下标方程组 |

说明：项目 `analyze_latex` 用 `\cr` 而不是 `\\` 表示换行；KaTeX 0.19.1 可渲染。
BTTR 词表仍不含矩阵/多行 token，因此这些样本对 BTTR 预期失败，主要看 VLM 是否能
保留二维结构；报告时与单行主表分开。

## 结论

- **主 490 条：不包含矩阵/多行。** 保持与训练分布一致，主指标可比。
- **多行/矩阵：只作为可选诊断附录**，不进入主表；如果时间不够，直接不做。
- 原作业要求的“分式、上下标、根号、复杂嵌套”已由主 490 条的 A–G 类覆盖。
