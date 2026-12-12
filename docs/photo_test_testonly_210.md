# CogniVerse 210 条 test-only 公式清单

本清单用于 **补充实拍测试**。它从 CROHME 官方 test2014/2016/2019 的标签中抽取，
并显式排除：

- 同伴 adapter 的 train / val / dev_prompt 标签；
- 本仓库 Phase 1 的 train / val 标签；
- 多行/矩阵结构（`\begin`、`\end`、`matrix`、`cases`、`array`、`aligned`、`multline`、`substack`、`\\`、`\cr` 等）；
- 超出 BTTR 词表的 token；
- 解析失败、少于 6 或多于 35 token 的公式；
- 490 条清单的质量 blocklist，以及本次人工复核标记的官方 test 异常标签。

每条公式按结构 shape 去重，7 位成员每人 30 条，7 个类别各 30 条。
**本清单仅用于测试，禁止用于训练、prompt/阈值选择、checkpoint 选择或预处理调参。**

## 分工与文件命名

| 组员 | 编号范围 | 数量 | 压缩包建议 |
| --- | --- | ---: | --- |
| 组员 1 | 1–30 | 30 | `member1.zip` |
| 组员 2 | 31–60 | 30 | `member2.zip` |
| 组员 3 | 61–90 | 30 | `member3.zip` |
| 组员 4 | 91–120 | 30 | `member4.zip` |
| 组员 5 | 121–150 | 30 | `member5.zip` |
| 组员 6 | 151–180 | 30 | `member6.zip` |
| 组员 7 | 181–210 | 30 | `member7.zip` |

全局文件名为 `1.png` … `210.png`，必须与公式编号一致；每人 30 张。

## 拍摄要求

- 白纸、黑笔；不要用红笔、荧光笔或铅笔。
- 一张照片只写一条公式；不要把题号写进照片。
- 公式完整入镜，四周留少量白边；正面拍摄，光线均匀，避免手影、反光和明显透视。
- 按清单 LaTeX 原样书写，保留分式、上下标、根号、积分上下限；不要自行化简或改题。
- 每人 30 张打成一个 zip，内部文件名保持全局编号。

## 与当前 490 条 photo_test 的关系

本清单是 **独立的补充测试**，不修改 `data/manifests/photo_test.jsonl`，
也不替换当前 490 条结果。它的公式来自官方 test 标签且排除了 adapter/本仓库
训练池，因此适合回答“未见公式上的照片识别”。但它与 E1 官方 test 共享公式
标签分布，不能声称与 E1 完全独立；同样不能在它上面调参。

## 公式清单

以下每条使用 `$$ ... $$` 公式块；请用支持 LaTeX 数学的 Markdown 预览，
或直接打开 [photo_test_testonly_210.pdf](photo_test_testonly_210.pdf) /
[photo_test_testonly_210.html](photo_test_testonly_210.html)。

### 组员 1（编号 1–30）

**1.** 分式与分式运算（fraction）· 来源 test2016, test2019

$$
[ab]=\frac{1}{2}(ab-ba)
$$

**2.** 分式与分式运算（fraction）· 来源 test2019

$$
c=\frac{b-1}{b+1}
$$

**3.** 分式与分式运算（fraction）· 来源 test2016

$$
\frac{1}{3}n(n-1)(2n-1)
$$

**4.** 分式与分式运算（fraction）· 来源 test2019

$$
\frac{1}{x}x=1
$$

**5.** 分式与分式运算（fraction / subscript）· 来源 test2016

$$
x_{0}=\tan\pi(t-\frac{1}{2})
$$

**6.** 根式与幂（root）· 来源 test2019

$$
a=3(4+\sqrt{10})\sqrt{10}/(5+14\sqrt{10})
$$

**7.** 根式与幂（root）· 来源 test2019

$$
a=3(\sqrt{10}-4)\sqrt{10}/(5-4\sqrt{10})
$$

**8.** 根式与幂（root）· 来源 test2014

$$
\sqrt[x]{b}
$$

**9.** 根式与幂（root）· 来源 test2019

$$
\beta=\sqrt{2ab}
$$

**10.** 根式与幂（root）· 来源 test2014

$$
\pm\sqrt[x]{b}
$$

**11.** 上下标与求和/积分（root / integral_sum）· 来源 test2019

$$
\int\sqrt{h(b)}db
$$

**12.** 上下标与求和/积分（subscript / superscript / integral_sum）· 来源 test2019

$$
\lim_{z\rightarrow1}\sum z^{n}
$$

**13.** 上下标与求和/积分（superscript / integral_sum）· 来源 test2016

$$
\int x^{n}u(x)dx
$$

**14.** 上下标与求和/积分（subscript / integral_sum）· 来源 test2019

$$
A=\int dxh(x)\sum_{j}B_{j}(x)b_{j}(x)
$$

**15.** 上标与指数（superscript）· 来源 test2014

$$
e^{2x}
$$

**16.** 上标与指数（superscript）· 来源 test2016

$$
z^{a}=x^{a+3}+ix^{a+6}
$$

**17.** 上标与指数（superscript）· 来源 test2016

$$
x^{2}+x^{3}+x^{5}=a+b
$$

**18.** 上标与指数（subscript / superscript）· 来源 test2014

$$
\log_{b}(y^{a})=a\log_{b}(y)
$$

**19.** 下标与基础方程（subscript）· 来源 test2014, test2016

$$
\lim_{x\rightarrow0}f(x)=0
$$

**20.** 下标与基础方程（subscript）· 来源 test2014

$$
x(t)=x_{1}(t)+x_{2}(t)
$$

**21.** 下标与基础方程（subscript）· 来源 test2016

$$
\sigma_{0}=\lim_{k\rightarrow0}\sigma_{0k}
$$

**22.** 下标与基础方程（subscript）· 来源 test2016

$$
C_{xx}=C_{xy}C_{yx}
$$

**23.** 复杂嵌套（fraction / superscript / nested）· 来源 test2019

$$
-\frac{(1-z^{2})(1+z)}{8}
$$

**24.** 复杂嵌套（fraction / superscript / root / nested）· 来源 test2016

$$
s=-1-\sqrt{1-\frac{\alpha^{2}}{4}}
$$

**25.** 复杂嵌套（fraction / superscript / nested）· 来源 test2014

$$
\cos(\sigma)>1-2(\frac{\sigma}{2})^{2}=1-\frac{\sigma^{2}}{2}
$$

**26.** 复杂嵌套（fraction / superscript / root / nested）· 来源 test2019

$$
\beta=\frac{1}{2}\sqrt{n^{2}-8n+d}
$$

**27.** 基础表达式与不等式（plain）· 来源 test2014

$$
\log(1+x)
$$

**28.** 基础表达式与不等式（plain）· 来源 test2014

$$
\cos(x+y)-\cos x\cos y-\sin x\sin y
$$

**29.** 基础表达式与不等式（plain）· 来源 test2014

$$
(a+bi)-(c+di)=(a-c)+(b-d)i
$$

**30.** 基础表达式与不等式（plain）· 来源 test2019

$$
e=\tan b/c
$$


### 组员 2（编号 31–60）

**31.** 分式与分式运算（fraction）· 来源 test2016

$$
\frac{1}{n+x}
$$

**32.** 分式与分式运算（fraction / superscript）· 来源 test2016

$$
-\frac{1}{8}c^{3}
$$

**33.** 分式与分式运算（fraction / subscript）· 来源 test2016

$$
E=E_{E}+\frac{1}{2}E_{C}
$$

**34.** 分式与分式运算（fraction）· 来源 test2016

$$
\frac{(n-1)(n+2)}{n(k+n)}+\frac{2}{nk}
$$

**35.** 根式与幂（superscript / root）· 来源 test2019

$$
A^{(1)}=a\cos\sqrt{3t}
$$

**36.** 根式与幂（root）· 来源 test2019

$$
y=\pm\sqrt{-u}
$$

**37.** 根式与幂（fraction / root）· 来源 test2016

$$
\beta=2\cos(\frac{\pi}{6})=\sqrt{3}
$$

**38.** 根式与幂（root）· 来源 test2016

$$
\sqrt{t}=\sqrt{x-4}
$$

**39.** 根式与幂（root）· 来源 test2019

$$
z\rightarrow\sqrt{z}
$$

**40.** 上下标与求和/积分（fraction / subscript / integral_sum）· 来源 test2019

$$
\sum q_{i}=-\frac{1}{4}
$$

**41.** 上下标与求和/积分（superscript / integral_sum）· 来源 test2016

$$
\int a(x)d^{2}x=\int b(x)d^{2}x=0
$$

**42.** 上下标与求和/积分（subscript / superscript / integral_sum）· 来源 test2019

$$
f(t)=\sum_{n=1}^{\infty}a_{n}t^{n}
$$

**43.** 上下标与求和/积分（subscript / superscript / integral_sum）· 来源 test2019

$$
\sum_{p=1}^{P}c_{p}n^{-2p}
$$

**44.** 上下标与求和/积分（fraction / subscript / superscript / integral_sum）· 来源 test2014

$$
\sum_{i=1}^{\infty}\frac{1}{2}
$$

**45.** 上标与指数（superscript）· 来源 test2016

$$
\tan^{2}(\alpha)g^{P}
$$

**46.** 上标与指数（subscript / superscript）· 来源 test2016

$$
y^{4}=(x-b_{1})^{3}(x-b_{2})^{3}
$$

**47.** 上标与指数（subscript / superscript）· 来源 test2014

$$
G_{b}=gG_{a}g^{-1}
$$

**48.** 上标与指数（subscript / superscript）· 来源 test2016

$$
v^{2}=v_{x}^{2}+v_{y}^{2}
$$

**49.** 下标与基础方程（subscript）· 来源 test2016

$$
p_{10}<p_{7}+p_{8}+p_{9}
$$

**50.** 下标与基础方程（subscript）· 来源 test2014

$$
n_{N}=N_{N}
$$

**51.** 下标与基础方程（subscript）· 来源 test2016

$$
n_{abc}=n_{a}+n_{b}+n_{c}
$$

**52.** 下标与基础方程（subscript）· 来源 test2016

$$
dx_{6}dx_{7}dx_{8}
$$

**53.** 复杂嵌套（superscript / root / nested）· 来源 test2014

$$
\sqrt{c^{2}}=\sqrt{810000+562500}
$$

**54.** 复杂嵌套（fraction / superscript / nested）· 来源 test2016

$$
y=\frac{5t^{3}-1}{1+t^{3}}
$$

**55.** 复杂嵌套（fraction / superscript / nested）· 来源 test2014

$$
\frac{x^{2}}{9}-\frac{y^{2}}{49}=1
$$

**56.** 复杂嵌套（subscript / root / nested）· 来源 test2016

$$
\sqrt{B_{\infty}}
$$

**57.** 基础表达式与不等式（plain）· 来源 test2019

$$
u=\tan(z)
$$

**58.** 基础表达式与不等式（plain）· 来源 test2019

$$
(t-x)(t+x)<0
$$

**59.** 基础表达式与不等式（plain）· 来源 test2019

$$
x+(y\div7)=7b
$$

**60.** 基础表达式与不等式（plain）· 来源 test2019

$$
\sin(\pi\alpha)=\sin(\pi\beta)=0
$$


### 组员 3（编号 61–90）

**61.** 分式与分式运算（fraction）· 来源 test2016

$$
\frac{8m(m+1)}{m+31}
$$

**62.** 分式与分式运算（fraction）· 来源 test2016

$$
\frac{1}{g}(g-B)\frac{1}{g+B}
$$

**63.** 分式与分式运算（fraction）· 来源 test2016

$$
s=\tan(\frac{\theta}{2})
$$

**64.** 分式与分式运算（fraction）· 来源 test2019

$$
\frac{1}{6}(n-1)n(n+1)
$$

**65.** 根式与幂（root）· 来源 test2014

$$
\sqrt{a}+\sqrt{b}
$$

**66.** 根式与幂（root）· 来源 test2019

$$
n=-1+\sqrt{15}
$$

**67.** 根式与幂（root）· 来源 test2016

$$
x=-2+\sqrt{3}
$$

**68.** 根式与幂（root）· 来源 test2014

$$
\sqrt{a}\times\sqrt{b}=\sqrt{ab}
$$

**69.** 上下标与求和/积分（fraction / subscript / superscript / integral_sum）· 来源 test2014

$$
\frac{1}{2}\int_{1}^{5}\cos(u)du
$$

**70.** 上下标与求和/积分（subscript / superscript / integral_sum）· 来源 test2019

$$
x^{2}=\sum_{a=1}^{3}x_{a}^{2}
$$

**71.** 上下标与求和/积分（subscript / superscript / integral_sum）· 来源 test2016

$$
\sum_{a}A^{i}_{aa}=\sum_{a}A^{ia}_{a}
$$

**72.** 上下标与求和/积分（subscript / integral_sum）· 来源 test2019

$$
A=\sum_{x}m_{x}(x)
$$

**73.** 上下标与求和/积分（subscript / superscript / root / integral_sum）· 来源 test2019

$$
V_{n-1}=\int d^{n-1}x\sqrt{h}
$$

**74.** 上标与指数（superscript）· 来源 test2019

$$
x^{n+1}+y^{2}+z^{2}
$$

**75.** 上标与指数（subscript / superscript）· 来源 test2016

$$
w^{2}=(w_{1})^{2}+(w_{2})^{2}
$$

**76.** 上标与指数（superscript）· 来源 test2016

$$
1+y+y^{2}+y^{3}+y^{4}=0
$$

**77.** 上标与指数（subscript / superscript）· 来源 test2016

$$
1-c_{1}x+c_{2}x^{2}-c_{3}x^{3}
$$

**78.** 上标与指数（superscript）· 来源 test2014

$$
n^{3}-n+3
$$

**79.** 下标与基础方程（subscript）· 来源 test2014

$$
\pm\theta_{0}
$$

**80.** 下标与基础方程（subscript）· 来源 test2019

$$
-(x-x_{0})=x_{0}-x
$$

**81.** 下标与基础方程（subscript）· 来源 test2014

$$
\log_{e}x
$$

**82.** 下标与基础方程（subscript）· 来源 test2019

$$
2n_{4}+(n_{2}+n_{4}-1)=3n_{4}+n_{2}
$$

**83.** 复杂嵌套（fraction / superscript / root / nested）· 来源 test2019

$$
|u|<\frac{1}{a}\tan(\frac{a}{\sqrt{1+a^{2}}}\frac\pi2)
$$

**84.** 复杂嵌套（fraction / root / nested）· 来源 test2014

$$
\frac{d}{d\theta}\sqrt{\theta}=\frac{1}{2\sqrt{\theta}}
$$

**85.** 复杂嵌套（fraction / superscript / root / nested）· 来源 test2016

$$
a=\frac{x^{1}+ix^{2}}{\sqrt{2\theta}}
$$

**86.** 复杂嵌套（fraction / subscript / nested）· 来源 test2019

$$
\frac{1}{2}+\frac{1}{n_{2}}+\frac{1}{n_{3}}>1
$$

**87.** 基础表达式与不等式（plain）· 来源 test2016

$$
E=\tan{\alpha}
$$

**88.** 基础表达式与不等式（plain）· 来源 test2019

$$
(a+b+c)
$$

**89.** 基础表达式与不等式（plain）· 来源 test2016

$$
[a]\times[b]
$$

**90.** 基础表达式与不等式（plain）· 来源 test2014

$$
-2x+\sin(2x+2)-2
$$


### 组员 4（编号 91–120）

**91.** 分式与分式运算（fraction）· 来源 test2016

$$
\frac{b(u)}{a(u)}
$$

**92.** 分式与分式运算（fraction）· 来源 test2016

$$
\frac{n-1}{2(k+n-2)}+\frac{1}{2k}
$$

**93.** 分式与分式运算（fraction / subscript）· 来源 test2019

$$
-bj_{21}=bj_{1}+b+\frac{1}{2b}
$$

**94.** 分式与分式运算（fraction）· 来源 test2019

$$
4n=\frac{2n\times2n}{n}
$$

**95.** 根式与幂（root）· 来源 test2016

$$
\sqrt{y}\log{y}
$$

**96.** 根式与幂（root）· 来源 test2014

$$
-j=-\sqrt{-1}
$$

**97.** 根式与幂（root）· 来源 test2019

$$
F(X)=\sqrt[3]{1+X}
$$

**98.** 根式与幂（root）· 来源 test2016

$$
(\sqrt{3}-\sqrt{2})<2c<(\sqrt{3}+\sqrt{2})
$$

**99.** 上下标与求和/积分（subscript / superscript / integral_sum）· 来源 test2014, test2019

$$
\sum_{k=1}^{n}a_{k}+\sum_{k=1}^{n}b_{k}
$$

**100.** 上下标与求和/积分（fraction / integral_sum）· 来源 test2014

$$
\int\frac{dv}{v}=\int2dx
$$

**101.** 上下标与求和/积分（fraction / subscript / integral_sum）· 来源 test2019

$$
\frac{1}{2\pi}\int dk_{loop}\int dl_{loop}
$$

**102.** 上下标与求和/积分（integral_sum）· 来源 test2016, test2019

$$
\int dyf(y)=1
$$

**103.** 上标与指数（superscript）· 来源 test2019

$$
\cos(X^{m})
$$

**104.** 上标与指数（superscript）· 来源 test2016

$$
Y^{1}+Y^{2}+Y^{3}=-t+3Y^{0}
$$

**105.** 上标与指数（superscript）· 来源 test2019

$$
a=-b^{-1}c+b^{-1}ab
$$

**106.** 上标与指数（superscript）· 来源 test2019

$$
2n+n(n-2)+2=n^{2}+2
$$

**107.** 上标与指数（subscript / superscript）· 来源 test2019

$$
\sin k_{n}x^{5}
$$

**108.** 下标与基础方程（subscript）· 来源 test2016

$$
\log p_{0}
$$

**109.** 下标与基础方程（subscript）· 来源 test2016

$$
\pi_{0}\pi_{0}\pi_{0}
$$

**110.** 下标与基础方程（subscript）· 来源 test2014

$$
\beta_{0}=1000
$$

**111.** 下标与基础方程（subscript）· 来源 test2016

$$
y\geq y_{1}
$$

**112.** 下标与基础方程（subscript）· 来源 test2019

$$
\lim_{r\rightarrow\infty}w=0
$$

**113.** 复杂嵌套（fraction / superscript / root / nested）· 来源 test2014

$$
\frac{a^{2}-a\sqrt{a}}{a-1}
$$

**114.** 复杂嵌套（fraction / superscript / root / nested）· 来源 test2016

$$
\frac{{q^{2}\sqrt{\pi}}}{{2g}}\sqrt{\frac{a-1}{{a}}}
$$

**115.** 复杂嵌套（fraction / superscript / nested）· 来源 test2019

$$
\frac{a}{b}=\frac{k^{2}+1}{k^{2}-1}
$$

**116.** 复杂嵌套（fraction / superscript / nested）· 来源 test2014

$$
(\frac{a}{b})^{n}=\frac{a^{n}}{b^{n}}
$$

**117.** 基础表达式与不等式（plain）· 来源 test2019

$$
3\times2+8+r-4
$$

**118.** 基础表达式与不等式（plain）· 来源 test2014

$$
\sin(\theta)+i\cos(\theta)
$$

**119.** 基础表达式与不等式（plain）· 来源 test2016

$$
(2a+b+1)\times(2a+b+1)
$$

**120.** 基础表达式与不等式（plain）· 来源 test2014

$$
(x\times x\times x)\times(x\times x)
$$


### 组员 5（编号 121–150）

**121.** 分式与分式运算（fraction / superscript）· 来源 test2019

$$
\sin^{2}x=\frac{1}{2}(1-\cos(2x))
$$

**122.** 分式与分式运算（fraction）· 来源 test2016

$$
\sin(\frac{2\pi k}{p})
$$

**123.** 分式与分式运算（fraction）· 来源 test2019

$$
a+\frac{1}{2}\geq0
$$

**124.** 分式与分式运算（fraction / subscript）· 来源 test2016

$$
c_{1}=t-1+3\times\frac{1}{2}=t+\frac{1}{2}
$$

**125.** 根式与幂（subscript / root）· 来源 test2014

$$
1+\sqrt{5}=x_{1}+y_{1}\sqrt{5}
$$

**126.** 根式与幂（subscript / root）· 来源 test2019

$$
x=x_{0}=2+\sqrt{3}
$$

**127.** 根式与幂（root）· 来源 test2016

$$
2c=\sqrt{6}-\sqrt{3}
$$

**128.** 根式与幂（root）· 来源 test2019

$$
\sqrt{ir(x)}
$$

**129.** 上下标与求和/积分（subscript / integral_sum）· 来源 test2016

$$
\int p_{i}dx_{i}
$$

**130.** 上下标与求和/积分（subscript / superscript / integral_sum）· 来源 test2019

$$
X(t)=\sum_{n}t^{n}X_{n}
$$

**131.** 上下标与求和/积分（superscript / integral_sum）· 来源 test2019

$$
z=\int dya^{-1}(y)
$$

**132.** 上下标与求和/积分（superscript / integral_sum）· 来源 test2016

$$
\sum I=\sum I^{(1)}+\sum I^{(2)}
$$

**133.** 上标与指数（superscript）· 来源 test2016

$$
(\sin x)^{-1}
$$

**134.** 上标与指数（superscript）· 来源 test2014

$$
a=-2xy-2y^{2}
$$

**135.** 上标与指数（subscript / superscript）· 来源 test2014

$$
t_{\theta}^{-1}=t_{-\theta}
$$

**136.** 上标与指数（superscript）· 来源 test2019

$$
a^{1}a^{2}a^{3}a^{4}a^{5}
$$

**137.** 下标与基础方程（subscript）· 来源 test2014

$$
\log_{a}xy=\log_{a}x+\log_{a}y
$$

**138.** 下标与基础方程（subscript）· 来源 test2016

$$
B_{3}-2B_{6}+B_{13}+B_{17}-B_{19}=0
$$

**139.** 下标与基础方程（subscript）· 来源 test2019

$$
y_{1}(x)\log x
$$

**140.** 下标与基础方程（subscript）· 来源 test2014

$$
|y_{2}-y_{1}|
$$

**141.** 下标与基础方程（subscript）· 来源 test2016

$$
y=x_{0}-x
$$

**142.** 复杂嵌套（subscript / superscript / nested）· 来源 test2016

$$
(-1)^{w_{6}+w_{7}+w_{8}+w_{9}}
$$

**143.** 复杂嵌套（fraction / superscript / root / nested）· 来源 test2016

$$
e^{\pm\frac{1}{\sqrt{2}}x}
$$

**144.** 复杂嵌套（subscript / nested）· 来源 test2014

$$
\lim F_{x_{n}}(a)=F_{x}(a)
$$

**145.** 复杂嵌套（fraction / subscript / nested）· 来源 test2014

$$
f_{d}=\frac{A_{max}-A}{A_{max}-A_{min}}
$$

**146.** 复杂嵌套（fraction / subscript / nested）· 来源 test2019

$$
\frac{n_{1}}{\sin\theta_{1}}=\frac{n_{2}}{\sin\theta_{2}}
$$

**147.** 基础表达式与不等式（plain）· 来源 test2019

$$
\cos{\alpha}=1
$$

**148.** 基础表达式与不等式（plain）· 来源 test2014

$$
\sin(a+b)
$$

**149.** 基础表达式与不等式（plain）· 来源 test2014

$$
z=\cos\theta+j\sin\theta
$$

**150.** 基础表达式与不等式（plain）· 来源 test2014

$$
(\tan x-3)(\tan x+1)=0
$$


### 组员 6（编号 151–180）

**151.** 分式与分式运算（fraction / subscript）· 来源 test2016

$$
-v_{1}+v_{2}+v_{3}=\frac{1}{2}
$$

**152.** 分式与分式运算（fraction）· 来源 test2019

$$
\frac{1}{2}\cos2\alpha
$$

**153.** 分式与分式运算（fraction）· 来源 test2016

$$
\frac{d+2e+f}{2}-\frac{a+2b+c}{2}
$$

**154.** 分式与分式运算（fraction）· 来源 test2014

$$
\frac{((j))((j)+1)}{2}+(j+1)
$$

**155.** 根式与幂（root）· 来源 test2019

$$
+\sqrt{p-1}
$$

**156.** 根式与幂（root）· 来源 test2019

$$
a=3(4+\sqrt{10})/(5+14\sqrt{10})
$$

**157.** 根式与幂（fraction / superscript / root）· 来源 test2016

$$
\frac{3}{4}(1\pm4\sqrt{3}c+4c^{2})
$$

**158.** 根式与幂（root）· 来源 test2014

$$
x+2+\sqrt{3}
$$

**159.** 上下标与求和/积分（integral_sum）· 来源 test2014

$$
\int-\cos\phi d\phi
$$

**160.** 上下标与求和/积分（superscript / integral_sum）· 来源 test2019

$$
\int d^{4}x(1+a^{4})
$$

**161.** 上下标与求和/积分（subscript / integral_sum）· 来源 test2014

$$
E_{tot}=\sum_{n}E_{n}
$$

**162.** 上下标与求和/积分（fraction / superscript / integral_sum）· 来源 test2014

$$
\int u^{8}\frac{du}{12}
$$

**163.** 上标与指数（superscript）· 来源 test2019

$$
(xy)^{-1}=y^{-1}x^{-1}
$$

**164.** 上标与指数（subscript / superscript）· 来源 test2014

$$
2^{2}b_{2}+2b_{1}+b_{0}
$$

**165.** 上标与指数（superscript）· 来源 test2016

$$
2(\sin\gamma S^{3})^{2}=1-\cos2\gamma S^{3}
$$

**166.** 上标与指数（superscript）· 来源 test2019

$$
4x^{3}-3x
$$

**167.** 下标与基础方程（subscript）· 来源 test2016

$$
|c|=|c_{1}|+|c_{2}|=0
$$

**168.** 下标与基础方程（subscript）· 来源 test2016, test2019

$$
X_{9}(X_{2}X_{7}-X_{3}X_{6})
$$

**169.** 下标与基础方程（subscript）· 来源 test2014

$$
m_{k}=p_{k}-p_{k-1}
$$

**170.** 下标与基础方程（subscript）· 来源 test2019

$$
\lim_{t\rightarrow\infty}|\gamma(t)|=\infty
$$

**171.** 复杂嵌套（subscript / root / nested）· 来源 test2019

$$
a-b\sqrt{P_{exc}}
$$

**172.** 复杂嵌套（fraction / root / nested）· 来源 test2014

$$
(\frac{\pi}{\sqrt{2}})
$$

**173.** 复杂嵌套（superscript / nested）· 来源 test2016

$$
\alpha^{i}-1^{\alpha^{k}}-1^{\alpha^{k}}-1
$$

**174.** 复杂嵌套（fraction / superscript / nested）· 来源 test2019

$$
(\frac{p2^{-p}}{1+p}+1)
$$

**175.** 复杂嵌套（fraction / subscript / root / nested）· 来源 test2019

$$
\frac{x_{1}}{\sqrt{\gamma}}+i\sqrt{\gamma}x_{2}
$$

**176.** 基础表达式与不等式（plain）· 来源 test2016

$$
ax+by+c=0
$$

**177.** 基础表达式与不等式（plain）· 来源 test2016

$$
(\log y)/y
$$

**178.** 基础表达式与不等式（plain）· 来源 test2016

$$
x+x(a)
$$

**179.** 基础表达式与不等式（plain）· 来源 test2016

$$
x=\cos(q)
$$

**180.** 基础表达式与不等式（plain）· 来源 test2019

$$
h\geq3\times2+1=7
$$


### 组员 7（编号 181–210）

**181.** 分式与分式运算（fraction）· 来源 test2019

$$
\frac{i}{k+i}=1-\frac{k}{k+i}
$$

**182.** 分式与分式运算（fraction）· 来源 test2019

$$
\cos(\frac{c\pi}{2})
$$

**183.** 分式与分式运算（fraction）· 来源 test2019

$$
b\geq\frac{1}{a-1}
$$

**184.** 分式与分式运算（fraction）· 来源 test2014

$$
\frac{3x}{3}+\frac{1}{3}=\frac{4}{3}
$$

**185.** 分式与分式运算（fraction）· 来源 test2016

$$
\frac{f}{2\sin\theta}
$$

**186.** 根式与幂（root）· 来源 test2014

$$
z=\sqrt{3}(\sqrt{2}+i)
$$

**187.** 根式与幂（root）· 来源 test2016

$$
2c>\sqrt{6}-\sqrt{3}
$$

**188.** 根式与幂（root）· 来源 test2016

$$
\sqrt{x-4}
$$

**189.** 根式与幂（root）· 来源 test2016

$$
y=\sqrt{2}c\sin\theta
$$

**190.** 上下标与求和/积分（subscript / superscript / integral_sum）· 来源 test2014

$$
\sum_{k=1}^{1}a_{k}=a_{1}
$$

**191.** 上下标与求和/积分（integral_sum）· 来源 test2019

$$
\int dz\int dw
$$

**192.** 上下标与求和/积分（subscript / superscript / integral_sum）· 来源 test2019

$$
\sum_{a}x_{a}^{2}
$$

**193.** 上下标与求和/积分（subscript / superscript / integral_sum）· 来源 test2014

$$
\sum_{i=1}^{n+1}i
$$

**194.** 上标与指数（superscript）· 来源 test2016

$$
xz=e^{u}+e^{v}+e^{-t-u+v}+1
$$

**195.** 上标与指数（superscript）· 来源 test2014

$$
(x-2)[(x^{2}-x)+(5x-5)]
$$

**196.** 上标与指数（superscript）· 来源 test2019

$$
x^{3}+xy^{3}+z^{2}
$$

**197.** 上标与指数（superscript）· 来源 test2014

$$
-abx-b^{2}y+a^{2}y+abz=0
$$

**198.** 下标与基础方程（subscript）· 来源 test2019

$$
\tan(2a)=(f_{xy}/f_{xx})
$$

**199.** 下标与基础方程（subscript）· 来源 test2014

$$
q_{eq}=1-p_{eq}
$$

**200.** 下标与基础方程（subscript）· 来源 test2014

$$
\lim_{t\rightarrow c}a_{1}(t)=a_{1}
$$

**201.** 下标与基础方程（subscript）· 来源 test2019

$$
-a_{p-1}+2a_{p}-a_{p+1}+X=0
$$

**202.** 复杂嵌套（fraction / subscript / nested）· 来源 test2014

$$
\lim\frac{|a_{n+1}x|}{|a_{n}|}<1
$$

**203.** 复杂嵌套（fraction / subscript / nested）· 来源 test2016

$$
y=2x-\frac{c_{i}+c_{j}}{2}
$$

**204.** 复杂嵌套（fraction / subscript / superscript / integral_sum / nested）· 来源 test2014

$$
\lim_{n\rightarrow\infty}\frac{8}{n^{3}}\sum_{i=1}^{n}i^{2}
$$

**205.** 复杂嵌套（fraction / subscript / superscript / integral_sum / nested）· 来源 test2019

$$
\frac{1}{e^{x}-1}=\sum_{n=1}^{\infty}e^{-nx}
$$

**206.** 基础表达式与不等式（plain）· 来源 test2016

$$
\beta=\cos{b}
$$

**207.** 基础表达式与不等式（plain）· 来源 test2014

$$
61\leq x\leq69
$$

**208.** 基础表达式与不等式（plain）· 来源 test2014

$$
\cos(nx)=2\cos(x)\cos[(n-1)x]-\cos[(n-2)x]
$$

**209.** 基础表达式与不等式（plain）· 来源 test2016

$$
\cos4\alpha=-1
$$

**210.** 基础表达式与不等式（plain）· 来源 test2014

$$
g(b)-g(a)=b-a
$$


## 质量与计数

- 公式总数：210
- 结构 shape 数：210
- 成员计数：{1: 30, 2: 30, 3: 30, 4: 30, 5: 30, 6: 30, 7: 30}
- 类别计数：{'分式与分式运算': 30, '根式与幂': 30, '上下标与求和/积分': 30, '上标与指数': 30, '下标与基础方程': 30, '复杂嵌套': 30, '基础表达式与不等式': 30}
- JSON：`data/photo_test/testonly_210/formulas.json`

生成命令：`PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/generate_photo_test_210_testonly.py`。
