# CogniVerse photo_test 490 条公式清单

本文件用于组内 7 名成员分头手写实拍。**每条公式拍一张照片，文件名必须使用公式编号**，例如第 47 条保存为 `47.png`。

公式来自 **CROHME 官方训练集** 的真实标签，按结构形状去重（变量名/数字归一化），
没有使用官方 test 图片或标签；真实手写照片独立采集。
CROHME 标签不保证数学上完全正确；已人工剔除 5 条明显误导/错误的标签，
见 `data/photo_test/formulas_490.json` 的 `quality_blocklist`。

## 分工

| 组员 | 编号范围 | 数量 | 压缩包建议 |
| --- | --- | ---: | --- |
| 组员 1 | 1–70 | 70 | `member1.zip` |
| 组员 2 | 71–140 | 70 | `member2.zip` |
| 组员 3 | 141–210 | 70 | `member3.zip` |
| 组员 4 | 211–280 | 70 | `member4.zip` |
| 组员 5 | 281–350 | 70 | `member5.zip` |
| 组员 6 | 351–420 | 70 | `member6.zip` |
| 组员 7 | 421–490 | 70 | `member7.zip` |

## 拍摄要求

- 白纸、黑笔；不要用红笔、荧光笔或铅笔。
- 一张照片只写一条公式；不要把题号写在照片里；照片文件名就是题号。
- 公式完整入镜，四周留少量白边；正面拍摄，光线均匀，避免手影、反光和明显透视。
- 保留上下标、分式、根号、积分上下限等结构；按清单的 LaTeX 写，不要自行化简或改题。
- 支持 PNG/JPEG/WebP；每人把 70 张图片打成一个 zip，文件名保持 `1.png` … `490.png`。

## 关于多行/矩阵

本清单 490 条全部为**单行公式**，与 CROHME/BTTR 训练标签一致。检查原始训练集：
`matrix` 标签为 0，`\begin`/`cases`/`\\`/`\cr` 均为 0；BTTR 词表也没有
`\begin`、`\end`、`matrix`、`cases` 等 token。因此主 photo_test 不加入多行公式；
多行/矩阵只建议作为单独的诊断附录，不混入主指标（见实验发现文档）。

## 公式清单

以下每条公式使用 `$$ ... $$` 公式块；请使用支持 LaTeX 数学的 Markdown 预览
（VSCode 内置预览、GitHub、Typora 等），或直接打开 [photo_test_490.pdf](photo_test_490.pdf)。

### 组员 1（编号 1–70）

**1.** 分式与分式运算（fraction）

$$
uv=-\frac{5}{9}
$$

**2.** 根式与幂（root）

$$
-a-b\sqrt{2}
$$

**3.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
S_{n}=\sum_{k=1}^{n}a_{k}
$$

**4.** 上标与指数（superscript）

$$
(-a)^{n}=a^{n}
$$

**5.** 下标与基础方程（subscript）

$$
f(k_{1})(h_{2})=h_{2}
$$

**6.** 复杂嵌套（subscript / superscript / nested）

$$
f(z)=(z-z_{j})^{n_{j}}g(z)
$$

**7.** 基础表达式与不等式（plain）

$$
f(x)\leq g(x)
$$

**8.** 分式与分式运算（fraction）

$$
y=f(a)+\frac{f(c)-f(a)}{c-a}(x-a)
$$

**9.** 根式与幂（superscript / root）

$$
(2\sqrt{21}-9)x^{2}+x+8-2\sqrt{21}=0
$$

**10.** 上下标与求和/积分（fraction / subscript / superscript / integral_sum）

$$
\int_{0}^{+\infty}\frac{\sin(x)}{x}dx=\frac{\pi}{2}
$$

**11.** 上标与指数（superscript）

$$
p^{2}+6p+5=0
$$

**12.** 下标与基础方程（subscript）

$$
(1-j)l_{1}=c-jb
$$

**13.** 复杂嵌套（fraction / superscript / nested）

$$
y=\frac{ax^{3}+bx^{2}+cx+d}{x}
$$

**14.** 基础表达式与不等式（plain）

$$
X=x+iy
$$

**15.** 分式与分式运算（fraction）

$$
r=\frac{p}{2\pi}
$$

**16.** 根式与幂（root）

$$
\sqrt{1+x}
$$

**17.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
\int^{H}_{\sigma-n}4dg_{j}
$$

**18.** 上标与指数（superscript）

$$
X^{3}+b=aX
$$

**19.** 下标与基础方程（subscript）

$$
y(0)=\alpha_{1}
$$

**20.** 复杂嵌套（superscript / root / nested）

$$
\sqrt{a}=2^{-n}\sqrt{4^{n}a}
$$

**21.** 基础表达式与不等式（plain）

$$
a(b+c)=ab+ac
$$

**22.** 分式与分式运算（fraction）

$$
\sin(\frac{\pi}{3})=\frac{1}{2}
$$

**23.** 根式与幂（root）

$$
\sqrt{C-\lambda}
$$

**24.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
\int\limits_{0}^{+\infty}x^{n}e^{-x}dx=n!
$$

**25.** 上标与指数（superscript）

$$
2^{x}=50x
$$

**26.** 下标与基础方程（subscript）

$$
u_{n+1}=(n+1)u_{n}
$$

**27.** 复杂嵌套（fraction / superscript / root / nested）

$$
\sqrt{3}=\frac{11\alpha-\alpha^{3}}{2}
$$

**28.** 基础表达式与不等式（plain）

$$
6a+2b=2x+y
$$

**29.** 分式与分式运算（fraction）

$$
G-M\leq\frac{I}{\pi}
$$

**30.** 根式与幂（superscript / root）

$$
\sqrt{3}^{H}
$$

**31.** 上下标与求和/积分（superscript / integral_sum）

$$
\int(2^{x}-3e^{x})dx
$$

**32.** 上标与指数（superscript）

$$
(x+1)(8x^{3}-4x^{2}-4x+1)=0
$$

**33.** 下标与基础方程（subscript）

$$
h=c_{0}+mf
$$

**34.** 复杂嵌套（fraction / root / nested）

$$
t=k\sqrt{\frac{m}{q}}
$$

**35.** 基础表达式与不等式（plain）

$$
B(p)<q+G
$$

**36.** 分式与分式运算（fraction）

$$
z=x-\frac{b}{3a}
$$

**37.** 根式与幂（root）

$$
-u-\sqrt{e}
$$

**38.** 上下标与求和/积分（fraction / subscript / superscript / integral_sum）

$$
g_{0}=\sum_{n=0}^{p-1}(\frac{n}{p})
$$

**39.** 上标与指数（superscript）

$$
f(xhx^{-1})=f(x)f(x^{-1})
$$

**40.** 下标与基础方程（subscript）

$$
f(x_{0})=Y
$$

**41.** 复杂嵌套（fraction / superscript / root / nested）

$$
\frac{3^{2}}{x}=\sqrt{16}
$$

**42.** 基础表达式与不等式（plain）

$$
f(xy)=f(x)+f(y)
$$

**43.** 分式与分式运算（fraction）

$$
\frac{19x}{4}=\frac{3}{4}
$$

**44.** 根式与幂（root）

$$
\sqrt{(x)}
$$

**45.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
\int_{a}^{b}f(x)dx\leq\int_{a}^{b}g(x)dx
$$

**46.** 上标与指数（superscript）

$$
kw^{k-1}=0
$$

**47.** 下标与基础方程（subscript）

$$
a_{n}s_{2}+a_{n-1}s_{1}+2a_{n-2}=0
$$

**48.** 复杂嵌套（fraction / superscript / nested）

$$
\frac{1-q}{(u+q)^{2}}+u=0
$$

**49.** 基础表达式与不等式（plain）

$$
a+b=b+a
$$

**50.** 分式与分式运算（fraction）

$$
\tan z=\frac{\sin z}{\cos z}
$$

**51.** 根式与幂（root）

$$
\sqrt{H}+g+c
$$

**52.** 上下标与求和/积分（fraction / integral_sum）

$$
\int\frac{1}{h(y)}dy=\int g(x)dx
$$

**53.** 上标与指数（subscript / superscript）

$$
a_{n}=n^{-\beta}
$$

**54.** 下标与基础方程（subscript）

$$
d_{fr}=d_{tc}+h_{fr}-t_{br}
$$

**55.** 复杂嵌套（fraction / subscript / superscript / nested）

$$
v_{2}=j^{2}e^{\frac{-2i\pi}{9}}
$$

**56.** 基础表达式与不等式（plain）

$$
o+\theta\leq(o)
$$

**57.** 分式与分式运算（fraction）

$$
x<\frac{c-b}{a}
$$

**58.** 根式与幂（superscript / root）

$$
x^{4}-4x^{3}\sqrt{2}+2x^{2}+4x\sqrt{2}+1
$$

**59.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
h(r)=\int_{-\infty}^{\infty}g(u)e^{iru}du
$$

**60.** 上标与指数（superscript）

$$
e^{i\theta}=\cos(\theta)+i\sin(\theta)
$$

**61.** 下标与基础方程（subscript）

$$
g=g_{x}
$$

**62.** 复杂嵌套（fraction / superscript / nested）

$$
2=\frac{p^{2}}{q^{2}}
$$

**63.** 基础表达式与不等式（plain）

$$
50!\cdot n=48!
$$

**64.** 分式与分式运算（fraction / subscript）

$$
X_{2}=\frac{-2-2i}{2}=-1-i
$$

**65.** 根式与幂（root）

$$
-f\sqrt{M}
$$

**66.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
f(z)=\sum_{n=-\infty}^{+\infty}a_{n}(z-a)^{n}
$$

**67.** 上标与指数（subscript / superscript）

$$
u_{2}=a^{2}u_{0}+ab+b
$$

**68.** 下标与基础方程（subscript）

$$
\beta_{n+1}=\beta_{n}
$$

**69.** 复杂嵌套（fraction / superscript / nested）

$$
\frac{a}{b}+\frac{-a}{b}=\frac{0}{b^{2}}
$$

**70.** 基础表达式与不等式（plain）

$$
\sin(a+b)=\sin a\cos b+\cos a\sin b
$$


### 组员 2（编号 71–140）

**71.** 分式与分式运算（fraction）

$$
5x-\frac{1}{4}x+\frac{1}{4}=1
$$

**72.** 根式与幂（root）

$$
C>\sqrt{q}
$$

**73.** 上下标与求和/积分（integral_sum）

$$
r<\int\gamma dB
$$

**74.** 上标与指数（superscript）

$$
8y^{3}-4py^{2}-8ry+4rp-q^{2}=0
$$

**75.** 下标与基础方程（subscript）

$$
y=zy_{1}
$$

**76.** 复杂嵌套（subscript / superscript / nested）

$$
c_{i}=y^{2}z^{m_{i}}
$$

**77.** 基础表达式与不等式（plain）

$$
(y-3)(y+3)+y(y+3)=0
$$

**78.** 分式与分式运算（fraction）

$$
\frac{dy}{dt}=y(a-by)
$$

**79.** 根式与幂（superscript / root）

$$
u^{3}=2+\sqrt{-121}=2+11\sqrt{-1}
$$

**80.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
\int\limits_{a}^{b}f(x)dx=F(b)-F(a)
$$

**81.** 上标与指数（superscript）

$$
r^{2}=x^{2}+y^{2}
$$

**82.** 下标与基础方程（subscript）

$$
j=a_{1}a_{2}a_{3}
$$

**83.** 复杂嵌套（fraction / root / nested）

$$
\sin(\frac{\pi}{4})=\frac{1}{\sqrt{2}}
$$

**84.** 基础表达式与不等式（plain）

$$
f(x)+g(x)=0
$$

**85.** 分式与分式运算（fraction）

$$
\pi=\frac{2\pi}{2}
$$

**86.** 根式与幂（root）

$$
\sqrt{-P+y}
$$

**87.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
\sum_{i=1}^{5}d_{i}^{2}=24
$$

**88.** 上标与指数（superscript）

$$
\cos(2x)=\cos^{2}(x)-\sin^{2}(x)
$$

**89.** 下标与基础方程（subscript）

$$
a_{1}a_{2}=a_{3}
$$

**90.** 复杂嵌套（fraction / subscript / nested）

$$
k=\sin\frac{\theta_{0}}{2}
$$

**91.** 基础表达式与不等式（plain）

$$
|a-b|\leq|a-c|+|c+b|
$$

**92.** 分式与分式运算（fraction）

$$
\theta=\frac{\alpha}{180}\pi
$$

**93.** 根式与幂（subscript / superscript / root）

$$
\sqrt{x}^{k\Delta}(i_{L})
$$

**94.** 上下标与求和/积分（superscript / integral_sum）

$$
\int2xdx=x^{2}+C
$$

**95.** 上标与指数（subscript / superscript）

$$
q(x)=a_{11}x_{1}^{2}
$$

**96.** 下标与基础方程（subscript）

$$
t_{2}=r_{2}-t_{1}
$$

**97.** 复杂嵌套（fraction / subscript / nested）

$$
1+z=\frac{a_{0}}{a(t)}
$$

**98.** 基础表达式与不等式（plain）

$$
\cos(a+b)=\cos(a)\cos(b)-\sin(a)\sin(b)
$$

**99.** 分式与分式运算（fraction）

$$
\frac{dcn(u)}{du}=-sn(u)dn(u)
$$

**100.** 根式与幂（superscript / root）

$$
x^{4}-x^{3}\sqrt{2}-3x^{2}+3x\sqrt{2}-1
$$

**101.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
f(z)=\sum_{n=-\infty}^{\infty}a_{n}(f)z^{n}
$$

**102.** 上标与指数（subscript / superscript）

$$
a_{1}^{q}=(x_{1}n+b_{1})^{q}
$$

**103.** 下标与基础方程（subscript）

$$
z_{0}=\theta
$$

**104.** 复杂嵌套（fraction / subscript / superscript / integral_sum / nested）

$$
\int\limits_{0}^{\infty}\frac{\sin^{2}x}{x^{2}}=\frac{\pi}{2}
$$

**105.** 基础表达式与不等式（plain）

$$
\phi(n)=(p-1)(q-1)=n+1-s
$$

**106.** 分式与分式运算（fraction）

$$
f(\alpha)=\frac{1}{2\pi}
$$

**107.** 根式与幂（root）

$$
\sqrt{\phi+c}
$$

**108.** 上下标与求和/积分（subscript / integral_sum）

$$
\sum p_{i}=1
$$

**109.** 上标与指数（superscript）

$$
x^{2}-x-6<0
$$

**110.** 下标与基础方程（subscript）

$$
n_{1}=-n_{2}
$$

**111.** 复杂嵌套（subscript / root / nested）

$$
y_{1}+y_{3}=\sqrt{z_{2}}
$$

**112.** 基础表达式与不等式（plain）

$$
x+(-x)=0
$$

**113.** 分式与分式运算（fraction）

$$
f(x)=\frac{1}{1+x}
$$

**114.** 根式与幂（superscript / root）

$$
\sqrt{V}^{\beta}
$$

**115.** 上下标与求和/积分（integral_sum）

$$
x=\sum a+\sum b
$$

**116.** 上标与指数（superscript）

$$
\sin^{2}(x)=1-\cos^{2}(x)
$$

**117.** 下标与基础方程（subscript）

$$
t_{0}\leq t\leq t_{1}
$$

**118.** 复杂嵌套（fraction / superscript / nested）

$$
1+\frac{h^{2}}{r^{2}}=\frac{1}{\sin^{2}\alpha}
$$

**119.** 基础表达式与不等式（plain）

$$
f(x)\leq0
$$

**120.** 分式与分式运算（fraction / superscript）

$$
h=\frac{1}{2}gt^{2}
$$

**121.** 根式与幂（root）

$$
\sqrt{-t-o+h}
$$

**122.** 上下标与求和/积分（superscript / integral_sum）

$$
\int x^{p}(1-x)^{q}dx
$$

**123.** 上标与指数（superscript）

$$
w^{5}=1-w
$$

**124.** 下标与基础方程（subscript）

$$
f_{n}=nf_{0}
$$

**125.** 复杂嵌套（superscript / root / nested）

$$
b=a\sqrt{1-e^{2}}
$$

**126.** 基础表达式与不等式（plain）

$$
a=b\cos C+c\cos B
$$

**127.** 分式与分式运算（fraction）

$$
X=\frac{x}{27}+\frac{y}{13}
$$

**128.** 根式与幂（root）

$$
\sigma(\sqrt{\beta})
$$

**129.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
\sum q_{i}c_{i}^{0}=0
$$

**130.** 上标与指数（superscript）

$$
6x^{3}-6x^{2}+12x+7=0
$$

**131.** 下标与基础方程（subscript）

$$
akb=-b(y-y_{0})
$$

**132.** 复杂嵌套（fraction / root / nested）

$$
A=\sqrt{a+\frac{1}{\sqrt{a+\frac{1}{\sqrt{a}}}}}+\sqrt{b}
$$

**133.** 基础表达式与不等式（plain）

$$
p=2r+1
$$

**134.** 分式与分式运算（fraction / superscript）

$$
X^{2}-2\times\frac{5}{4}X+1=0
$$

**135.** 根式与幂（root）

$$
\sqrt{a}\sqrt{b}=\sqrt{ab}
$$

**136.** 上下标与求和/积分（fraction / subscript / superscript / integral_sum）

$$
\sum_{n=0}^{\infty}\frac{1}{n!}=e
$$

**137.** 上标与指数（superscript）

$$
f(x)=x^{2}
$$

**138.** 下标与基础方程（subscript）

$$
x(t)=v_{0}\cos\alpha t
$$

**139.** 复杂嵌套（superscript / root / nested）

$$
x=\sqrt{r^{2}+a^{2}}\sin\theta\cos\phi
$$

**140.** 基础表达式与不等式（plain）

$$
\log5+\log4x=2
$$


### 组员 3（编号 141–210）

**141.** 分式与分式运算（fraction）

$$
\cos x\le\frac{\sin x}{x}
$$

**142.** 根式与幂（root）

$$
\sqrt{Y-pa}
$$

**143.** 上下标与求和/积分（integral_sum）

$$
\mu+\sum A\leq\sum j
$$

**144.** 上标与指数（subscript / superscript）

$$
f^{-1}(x)=\log_{a}(x)
$$

**145.** 下标与基础方程（subscript）

$$
f(a_{1})\leq f(a_{2})
$$

**146.** 复杂嵌套（fraction / superscript / integral_sum / nested）

$$
\sum x-\frac{\beta}{k}\neq\frac{T-o}{y^{e}(\phi)}
$$

**147.** 基础表达式与不等式（plain）

$$
2\pi xy=t
$$

**148.** 分式与分式运算（fraction）

$$
\tan(\frac{\pi}{2})=\infty
$$

**149.** 根式与幂（subscript / superscript / root）

$$
-v-\sqrt{zB}^{t}i_{nqk}
$$

**150.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
\int_{0}^{\infty}dxx^{n}
$$

**151.** 上标与指数（superscript）

$$
(x+1)^{n+1}=(x+1)(x+1)^{n}
$$

**152.** 下标与基础方程（subscript）

$$
a_{2}=-1
$$

**153.** 复杂嵌套（fraction / superscript / nested）

$$
\cos x=1-\frac{x^{2}}{2}+o(x^{3})
$$

**154.** 基础表达式与不等式（plain）

$$
q=1+\alpha(1-\cos\theta)
$$

**155.** 分式与分式运算（fraction）

$$
\frac{p}{1-e}=a+c
$$

**156.** 根式与幂（root）

$$
\sqrt{13h}
$$

**157.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
\sum_{i=1}^{36}i=666
$$

**158.** 上标与指数（superscript）

$$
e^{(t+u)a}=e^{ta}\times e^{ua}
$$

**159.** 下标与基础方程（subscript）

$$
r_{4}=-r_{0}-r_{1}-r_{2}-r_{3}
$$

**160.** 复杂嵌套（fraction / subscript / superscript / integral_sum / nested）

$$
f(s)=\sum_{n=1}^{\infty}\frac{a_{n}}{n^{s}}
$$

**161.** 基础表达式与不等式（plain）

$$
2+3xy>10
$$

**162.** 分式与分式运算（fraction）

$$
\gamma=1+\frac{1}{n}
$$

**163.** 根式与幂（superscript / root）

$$
\sqrt{V+q}^{N}
$$

**164.** 上下标与求和/积分（superscript / integral_sum）

$$
\beta^{E+e}+0<\int\beta dk
$$

**165.** 上标与指数（superscript）

$$
x^{\prime}=x\cos\theta+y\sin\theta
$$

**166.** 下标与基础方程（subscript）

$$
10a_{5}a_{2}-2a_{4}a_{3}=0
$$

**167.** 复杂嵌套（fraction / superscript / nested）

$$
p=\frac{r^{n+1}}{b^{n}}
$$

**168.** 基础表达式与不等式（plain）

$$
\sin x=\sin(x+2\pi k)
$$

**169.** 分式与分式运算（fraction）

$$
|x-\frac{a}{b}|\leq\frac{1}{b(n+1)}
$$

**170.** 根式与幂（root）

$$
\sqrt{A+\infty}
$$

**171.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
X(t)=X(0)+\int_{0}^{t}X(s)ds
$$

**172.** 上标与指数（superscript）

$$
y(x)=x^{2}-n
$$

**173.** 下标与基础方程（subscript）

$$
k_{1}=k_{2}
$$

**174.** 复杂嵌套（fraction / subscript / superscript / nested）

$$
u_{1}=e^{\frac{2i\pi}{9}}
$$

**175.** 基础表达式与不等式（plain）

$$
\sin(-x)=-\sin(x)
$$

**176.** 分式与分式运算（fraction）

$$
\frac{f(x)}{x}=\sin\frac{1}{x}
$$

**177.** 根式与幂（superscript / root）

$$
x^{2}+2x\sqrt{2}+1
$$

**178.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
\sum_{i=1}^{n}a_{ii}
$$

**179.** 上标与指数（subscript / superscript）

$$
g_{ij}=-a^{2}(t)\gamma_{ij}
$$

**180.** 下标与基础方程（subscript）

$$
a_{p}=p-n_{p}
$$

**181.** 复杂嵌套（fraction / superscript / integral_sum / nested）

$$
\int x^{2}dx=\frac{x^{n+1}}{n+1}+C
$$

**182.** 基础表达式与不等式（plain）

$$
x=\sin(y)
$$

**183.** 分式与分式运算（fraction / subscript / superscript）

$$
s=s_{0}t+\frac{1}{2}at^{2}
$$

**184.** 根式与幂（superscript / root）

$$
e-\sqrt{E}^{\mu}
$$

**185.** 上下标与求和/积分（integral_sum）

$$
f-R=\sum z
$$

**186.** 上标与指数（superscript）

$$
p^{2}\neq0
$$

**187.** 下标与基础方程（subscript）

$$
x_{i}\neq0
$$

**188.** 复杂嵌套（superscript / root / nested）

$$
a=\sqrt{b^{2}-c^{2}\sin^{2}\beta}+c\cos\beta
$$

**189.** 基础表达式与不等式（plain）

$$
f(x)=f(y)
$$

**190.** 分式与分式运算（fraction）

$$
\sin x+\sin y=2\sin(\frac{x+y}{2})\cos(\frac{x-y}{2})
$$

**191.** 根式与幂（root）

$$
\sqrt{m-h+I}
$$

**192.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
f(z)=\sum_{n=0}^{\infty}a_{n}(z-a)^{n}
$$

**193.** 上标与指数（superscript）

$$
e^{ix}=\cos x+i\sin x
$$

**194.** 下标与基础方程（subscript）

$$
a_{n-1}a_{n}=a_{1}
$$

**195.** 复杂嵌套（fraction / subscript / superscript / nested）

$$
b=\frac{4}{3}\pi\frac{(2r_{0})^{3}}{2}
$$

**196.** 基础表达式与不等式（plain）

$$
\cos(\beta)=\sin(\alpha)
$$

**197.** 分式与分式运算（fraction）

$$
\frac{h}{k}=-\frac{3}{2}
$$

**198.** 根式与幂（subscript / superscript / root）

$$
f=d^{3}a_{2}+3bd^{2}a_{3}=27i\sqrt{3}
$$

**199.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
\sum_{i=2n+3m}^{10}ix
$$

**200.** 上标与指数（superscript）

$$
f(x)=(x+1)(x^{2}+1)
$$

**201.** 下标与基础方程（subscript）

$$
\gamma=\gamma_{0}
$$

**202.** 复杂嵌套（fraction / superscript / root / nested）

$$
x=\frac{-b\pm\sqrt{b^{2}-4ac}}{2a}
$$

**203.** 基础表达式与不等式（plain）

$$
ax+b<c
$$

**204.** 分式与分式运算（fraction）

$$
f(0)=-\frac{1}{2}
$$

**205.** 根式与幂（superscript / root）

$$
-H\sqrt{g-(g)}^{P}
$$

**206.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
n=\sum_{i=1}^{h}d_{i}^{2}
$$

**207.** 上标与指数（superscript）

$$
(y-1)(4y^{2}+2y-1)^{2}=0
$$

**208.** 下标与基础方程（subscript）

$$
s_{k}=x_{k+1}-x_{k}
$$

**209.** 复杂嵌套（fraction / subscript / nested）

$$
a=\frac{f(x_{1})-f(x_{2})}{x_{1}-x_{2}}
$$

**210.** 基础表达式与不等式（plain）

$$
f(g(x))=x
$$


### 组员 4（编号 211–280）

**211.** 分式与分式运算（fraction / superscript）

$$
x^{-1}=\frac{1}{x}
$$

**212.** 根式与幂（root）

$$
f(x)=\sqrt{x}
$$

**213.** 上下标与求和/积分（fraction / integral_sum）

$$
\int\frac{1}{y}+\frac{1}{1-y}dy=\int dx
$$

**214.** 上标与指数（superscript）

$$
(a-b)^{2}=a^{2}-2ab+b^{2}
$$

**215.** 下标与基础方程（subscript）

$$
X_{1}=5
$$

**216.** 复杂嵌套（fraction / subscript / root / nested）

$$
x_{1}=\frac{(1-\frac{2}{\sqrt{N-1}})N}{L}
$$

**217.** 基础表达式与不等式（plain）

$$
y=v\sin(u)
$$

**218.** 分式与分式运算（fraction / subscript）

$$
f_{1}(z)=\frac{(1+i)z}{2}
$$

**219.** 根式与幂（root）

$$
p+1+2\sqrt{p}
$$

**220.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
x=\sum_{i=0}^{n-1}x_{i}e^{i}
$$

**221.** 上标与指数（superscript）

$$
x^{2}-dy^{2}=\pm1
$$

**222.** 下标与基础方程（subscript）

$$
u_{n+2}=2u_{n+1}+u_{n}
$$

**223.** 复杂嵌套（fraction / superscript / nested）

$$
\frac{x^{2}-1}{x+1}=x-1
$$

**224.** 基础表达式与不等式（plain）

$$
v(1)=v(-1)=0
$$

**225.** 分式与分式运算（fraction）

$$
\frac{6}{5}X=21
$$

**226.** 根式与幂（superscript / root）

$$
\sqrt{V}^{m-P}
$$

**227.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
\lim_{n}\sum_{k=1}^{n}b_{k}=b
$$

**228.** 上标与指数（superscript）

$$
\cos x+i\sin x=e^{ix}
$$

**229.** 下标与基础方程（subscript）

$$
z_{2}=-(y_{1}+y_{3})(y_{2}+y_{4})
$$

**230.** 复杂嵌套（fraction / root / nested）

$$
\sqrt[x]{\frac{a}{b}}=\frac{\sqrt[x]{a}}{\sqrt[x]{b}}
$$

**231.** 基础表达式与不等式（plain）

$$
k-a=h-f
$$

**232.** 分式与分式运算（fraction）

$$
ev(p)=10\log(\frac{p}{1-p})
$$

**233.** 根式与幂（superscript / root）

$$
X^{3}-\sqrt{7}X^{2}-7X-\sqrt{7}=0
$$

**234.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
m(b-a)\leq\int\limits_{a}^{b}f(x)dx\leq M(b-a)
$$

**235.** 上标与指数（subscript / superscript）

$$
nY_{1}^{(n)}=k
$$

**236.** 下标与基础方程（subscript）

$$
x_{i}=x_{0}+ih
$$

**237.** 复杂嵌套（fraction / subscript / nested）

$$
\frac{p}{q}=\frac{p_{0}}{q_{0}}
$$

**238.** 基础表达式与不等式（plain）

$$
q=a1+bi+cj+dk
$$

**239.** 分式与分式运算（fraction）

$$
x=\sin(\frac{\alpha}{2})
$$

**240.** 根式与幂（superscript / root）

$$
2z^{2}-3z-3-\sqrt{2}=0
$$

**241.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
\sum_{i=1}^{n}k_{i}=\sum_{j=1}^{m}q_{j}
$$

**242.** 上标与指数（superscript）

$$
f(x)=2x^{2}+4x-5
$$

**243.** 下标与基础方程（subscript）

$$
f(e_{i})=y_{i}
$$

**244.** 复杂嵌套（fraction / superscript / nested）

$$
Y=\frac{1}{1+e^{-X}}
$$

**245.** 基础表达式与不等式（plain）

$$
z=r(\cos\theta+i\sin\theta)
$$

**246.** 分式与分式运算（fraction / superscript）

$$
\cos^{3}y=\frac{1}{4}(\cos3y+3\cos y)
$$

**247.** 根式与幂（subscript / root）

$$
z_{1}=1+\sqrt{2}
$$

**248.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
u=\sum_{i=1}^{k}u_{i}
$$

**249.** 上标与指数（superscript）

$$
n\leq T^{B+p}
$$

**250.** 下标与基础方程（subscript）

$$
u_{n}=-3n+1
$$

**251.** 复杂嵌套（fraction / superscript / nested）

$$
\frac{1}{n^{2}}\leq\frac{1}{n-1}-\frac{1}{n}
$$

**252.** 基础表达式与不等式（plain）

$$
P-m\geq(3)
$$

**253.** 分式与分式运算（fraction）

$$
\frac{du}{ds}=0
$$

**254.** 根式与幂（root）

$$
L+C=\sqrt{\sigma}
$$

**255.** 上下标与求和/积分（fraction / subscript / integral_sum）

$$
6\sum_{V>E}m-\frac{R}{H}
$$

**256.** 上标与指数（superscript）

$$
w^{2}=-1+w
$$

**257.** 下标与基础方程（subscript）

$$
y(t)=tx_{d}(t)
$$

**258.** 复杂嵌套（fraction / superscript / root / nested）

$$
\cos\alpha=\frac{a}{\sqrt{a^{2}+b^{2}+c^{2}}}
$$

**259.** 基础表达式与不等式（plain）

$$
F(x)=\log|x|+2
$$

**260.** 分式与分式运算（fraction）

$$
V=\frac{E}{T}
$$

**261.** 根式与幂（subscript / superscript / root）

$$
\sqrt{\phi(w)}^{s+B}q_{u}
$$

**262.** 上下标与求和/积分（fraction / subscript / superscript / root / integral_sum）

$$
\int\limits_{0}^{\infty}\sqrt{x}e^{-x}dx=\frac{\pi}{2}
$$

**263.** 上标与指数（superscript）

$$
2\log(n)=\log(n)^{2}
$$

**264.** 下标与基础方程（subscript）

$$
\gamma_{y}(0)=y_{1}
$$

**265.** 复杂嵌套（subscript / superscript / root / nested）

$$
\sin\theta_{max}=\sqrt{n_{c}^{2}-n_{g}^{2}}
$$

**266.** 基础表达式与不等式（plain）

$$
f(n)=2+0=2
$$

**267.** 分式与分式运算（fraction）

$$
X=\frac{ad(c-b)-cb(a-d)}{dc-ab}
$$

**268.** 根式与幂（root）

$$
G+\sqrt{k}
$$

**269.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
\sum_{n=0}^{\infty}f_{n}(x)
$$

**270.** 上标与指数（superscript）

$$
y^{2}=ax^{3}+bx^{2}+cx+d
$$

**271.** 下标与基础方程（subscript）

$$
u_{1}=au_{0}+b
$$

**272.** 复杂嵌套（fraction / subscript / nested）

$$
m_{i}=\frac{x_{i}+x_{i+1}}{2}
$$

**273.** 基础表达式与不等式（plain）

$$
ad-bc\neq0
$$

**274.** 分式与分式运算（fraction / subscript）

$$
n_{1}=n_{2}=\frac{1}{2}n_{e}
$$

**275.** 根式与幂（superscript / root）

$$
x^{3}+3x^{2}\sqrt{3}-3x-\sqrt{3}
$$

**276.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
S=(\sum_{i=1}^{n}\theta_{i}-(n-2)\pi)r^{2}
$$

**277.** 上标与指数（superscript）

$$
y(x+kp)=(x+kp)^{2}-n
$$

**278.** 下标与基础方程（subscript）

$$
n_{1}\sin i_{1}=n_{2}\sin i_{2}
$$

**279.** 复杂嵌套（superscript / root / nested）

$$
c=\sqrt{a^{2}+b^{2}-2ab\cos\gamma}
$$

**280.** 基础表达式与不等式（plain）

$$
x(t)=x(t-1)
$$


### 组员 5（编号 281–350）

**281.** 分式与分式运算（fraction / subscript）

$$
\alpha_{n+1}-3\beta=\frac{2}{3}\alpha_{n}+\beta-3\beta
$$

**282.** 根式与幂（root）

$$
X=\sqrt{x}
$$

**283.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
z^{3}(X)=\sum_{i=1}^{n}x_{i}p_{i}^{3}
$$

**284.** 上标与指数（superscript）

$$
\cos^{2}\phi+\sin^{2}\phi=1
$$

**285.** 下标与基础方程（subscript）

$$
a_{tan}=r\alpha
$$

**286.** 复杂嵌套（superscript / root / nested）

$$
\sqrt{x^{2}}=|x|
$$

**287.** 基础表达式与不等式（plain）

$$
2x+1=5
$$

**288.** 分式与分式运算（fraction / subscript）

$$
\beta_{n}=\beta_{0}+\frac{2n\pi}{d}
$$

**289.** 根式与幂（fraction / root）

$$
\sqrt[n]{1}=\cos\frac{2k\pi}{n}+i\sin\frac{2k\pi}{n}
$$

**290.** 上下标与求和/积分（subscript / superscript / root / integral_sum）

$$
\int^{S}_{d-h}\sqrt{g}dE
$$

**291.** 上标与指数（superscript）

$$
a(v^{2})=a((-v)^{2})
$$

**292.** 下标与基础方程（subscript）

$$
n_{1}\sin(\theta_{1})=n_{2}\sin(\theta_{2})
$$

**293.** 复杂嵌套（subscript / root / nested）

$$
y_{2}+y_{4}=-\sqrt{z_{2}}
$$

**294.** 基础表达式与不等式（plain）

$$
f(x)\cdot h(x)=(x+1)(2x-3)
$$

**295.** 分式与分式运算（fraction / subscript）

$$
u_{n}=\frac{1}{n}
$$

**296.** 根式与幂（root）

$$
r=\sqrt{\theta}
$$

**297.** 上下标与求和/积分（integral_sum）

$$
2\sum Y\leq g+L-\theta
$$

**298.** 上标与指数（superscript）

$$
x^{5}-10q^{2}x=p
$$

**299.** 下标与基础方程（subscript）

$$
\theta(p_{c})=0
$$

**300.** 复杂嵌套（fraction / superscript / root / nested）

$$
\sqrt{\frac{x-3}{2}}+21^{x}=g(x)
$$

**301.** 基础表达式与不等式（plain）

$$
n=1500
$$

**302.** 分式与分式运算（fraction）

$$
\frac{1}{g(y)}\frac{dy}{dx}=f(x)
$$

**303.** 根式与幂（superscript / root）

$$
x^{4}+6x^{3}\sqrt{3}+8x^{2}-2x\sqrt{3}-1
$$

**304.** 上下标与求和/积分（subscript / integral_sum）

$$
y=\sum_{e\geq R}e
$$

**305.** 上标与指数（subscript / superscript）

$$
f=d^{5}a_{4}+5bd^{4}a_{5}=-32
$$

**306.** 下标与基础方程（subscript）

$$
dt=dt_{0}
$$

**307.** 复杂嵌套（subscript / superscript / integral_sum / nested）

$$
f(x)=\sum_{n=-\infty}^{\infty}a_{n}=x^{\alpha_{n}}
$$

**308.** 基础表达式与不等式（plain）

$$
j<\lambda(n)
$$

**309.** 分式与分式运算（fraction）

$$
\frac{\sin(x)}{\cos(x)}=\tan(x)
$$

**310.** 根式与幂（superscript / root）

$$
\sqrt{x}=10^{(\log x)/2}
$$

**311.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
\sum_{i=1}^{n}\alpha_{i}^{2}=1
$$

**312.** 上标与指数（superscript）

$$
2^{x+1}-2^{x}=16
$$

**313.** 下标与基础方程（subscript）

$$
q_{n-1}=a_{n}
$$

**314.** 复杂嵌套（fraction / superscript / nested）

$$
a=b^{\frac{q^{d}-1}{2}}
$$

**315.** 基础表达式与不等式（plain）

$$
y=a\cdot\sin(2\pi ft)
$$

**316.** 分式与分式运算（fraction）

$$
\frac{1}{g(y)}dy=f(x)dx
$$

**317.** 根式与幂（subscript / superscript / root）

$$
(x_{1}+y_{1}\sqrt{n})^{k}
$$

**318.** 上下标与求和/积分（fraction / subscript / superscript / integral_sum）

$$
\sum_{i=1}^{n}i=\frac{1}{2}n(n+1)
$$

**319.** 上标与指数（superscript）

$$
-I-S^{s}\geq-E
$$

**320.** 下标与基础方程（subscript）

$$
ap_{0}+bq_{0}=1
$$

**321.** 复杂嵌套（subscript / superscript / root / nested）

$$
r=|y_{0}-b|\sqrt{1+y_{0}^{2}}
$$

**322.** 基础表达式与不等式（plain）

$$
h(\theta)=0
$$

**323.** 分式与分式运算（fraction）

$$
\theta=\frac{2k\pi}{q}
$$

**324.** 根式与幂（root）

$$
2\alpha+3\sqrt{\beta}
$$

**325.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
\sum_{j=1}^{i}x_{j}^{p}\leq9^{p}i
$$

**326.** 上标与指数（superscript）

$$
e^{i(n-k)x}e^{-ikx}=e^{i(n-2k)x}
$$

**327.** 下标与基础方程（subscript）

$$
a_{n}=o(b_{n})
$$

**328.** 复杂嵌套（fraction / subscript / superscript / root / nested）

$$
t=\frac{t_{0}}{\sqrt{1-\frac{v^{2}}{c^{2}}}}
$$

**329.** 基础表达式与不等式（plain）

$$
x=61-5=56
$$

**330.** 分式与分式运算（fraction）

$$
\frac{5}{n}=\frac{1}{a}+\frac{1}{b}+\frac{1}{c}
$$

**331.** 根式与幂（root）

$$
\sqrt{X-j-a}
$$

**332.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
\sum_{k=1}^{4}k^{2}
$$

**333.** 上标与指数（subscript / superscript）

$$
u_{n}=u_{p}q^{n-p}
$$

**334.** 下标与基础方程（subscript）

$$
f_{p}(x)=4px(1-x)
$$

**335.** 复杂嵌套（fraction / subscript / root / nested）

$$
x_{2}=\frac{-1+i\sqrt{7}}{2}
$$

**336.** 基础表达式与不等式（plain）

$$
x+10=20
$$

**337.** 分式与分式运算（fraction）

$$
\frac{\sin x}{x}=\frac{\sin x-\sin0}{x-0}
$$

**338.** 根式与幂（root）

$$
\sqrt{x\times y}=\sqrt{x}\times\sqrt{y}
$$

**339.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
\int_{-\infty}^{+\infty}p_{X}(x)dx=1
$$

**340.** 上标与指数（superscript）

$$
100-X^{2}=96
$$

**341.** 下标与基础方程（subscript）

$$
p_{n}-p_{1}=s(k)
$$

**342.** 复杂嵌套（fraction / subscript / root / nested）

$$
y_{1}=\frac{1}{\sqrt{2}}
$$

**343.** 基础表达式与不等式（plain）

$$
b=c\sin B=c\cos A
$$

**344.** 分式与分式运算（fraction）

$$
u=-1-\frac{5}{12}q+w
$$

**345.** 根式与幂（root）

$$
-j+\sqrt{z}
$$

**346.** 上下标与求和/积分（integral_sum）

$$
\int\cos tdt=\sin t
$$

**347.** 上标与指数（superscript）

$$
dx^{3}+(4e-c^{2})x^{2}-2cdx-d^{2}=0
$$

**348.** 下标与基础方程（subscript）

$$
y_{k}=f(x_{k+1})-f(x_{k})
$$

**349.** 复杂嵌套（fraction / superscript / root / nested）

$$
a=\frac{\pm1}{\sqrt{1-\beta^{2}}}
$$

**350.** 基础表达式与不等式（plain）

$$
x(t)=a+r\cdot\cos(vt)
$$


### 组员 6（编号 351–420）

**351.** 分式与分式运算（fraction）

$$
\frac{5x-7}{3}\leq2x+5
$$

**352.** 根式与幂（superscript / root）

$$
c\cdot(\sqrt[3]{2})^{2}+b\cdot(\sqrt[3]{2})+a=0
$$

**353.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
q=\sum_{i=1}^{r}c_{i}l_{i}^{2}
$$

**354.** 上标与指数（superscript）

$$
f(x)=X^{2}-4X-5
$$

**355.** 下标与基础方程（subscript）

$$
\lim(u_{n})=-\infty
$$

**356.** 复杂嵌套（fraction / superscript / nested）

$$
1=\frac{pe^{\frac{p}{q}}}{q}
$$

**357.** 基础表达式与不等式（plain）

$$
\pi(x)=m
$$

**358.** 分式与分式运算（fraction）

$$
\cos(x)+\cos(x+\frac{2}{3}\pi)+\cos(x+\frac{4}{3}\pi)=0
$$

**359.** 根式与幂（root）

$$
x=-\sqrt{y-3}
$$

**360.** 上下标与求和/积分（fraction / integral_sum）

$$
g\geq\frac{b}{\sum p}
$$

**361.** 上标与指数（superscript）

$$
o(x^{2n+1})=o(x^{2n+2})
$$

**362.** 下标与基础方程（subscript）

$$
k_{1}=k_{t}=k
$$

**363.** 复杂嵌套（subscript / superscript / nested）

$$
u_{n}=aq^{n-n_{0}}
$$

**364.** 基础表达式与不等式（plain）

$$
x(\theta)=a\sin(\theta)
$$

**365.** 分式与分式运算（fraction）

$$
\frac{a}{\sin A}=\frac{b}{\sin B}=\frac{c}{\sin C}
$$

**366.** 根式与幂（root）

$$
\sqrt{\lambda-h}
$$

**367.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
P(x)=\sum_{i=0}^{n}a_{j}x^{j}
$$

**368.** 上标与指数（superscript）

$$
3x^{2}+5x+3=0
$$

**369.** 下标与基础方程（subscript）

$$
f(x_{p})=f(x_{q})=0
$$

**370.** 复杂嵌套（subscript / root / nested）

$$
x_{0}=\sqrt{2-\sqrt{2+\sqrt{2+\sqrt{2+\sqrt{3}}}}}
$$

**371.** 基础表达式与不等式（plain）

$$
-y<s(A)
$$

**372.** 分式与分式运算（fraction）

$$
y=\frac{x\prime\sin\theta+y\prime\sin(w\prime+\theta)}{\sin w}
$$

**373.** 根式与幂（root）

$$
f(x)=a\sqrt{x}
$$

**374.** 上下标与求和/积分（fraction / subscript / superscript / root / integral_sum）

$$
\int\limits_{0}^{\infty}\sqrt{x}e^{-x}dx=\frac{1}{2}\sqrt{\pi}
$$

**375.** 上标与指数（superscript）

$$
ds^{2}=dx^{2}+dy^{2}+dz^{2}
$$

**376.** 下标与基础方程（subscript）

$$
a_{n}=a_{1}+(n-1)d
$$

**377.** 复杂嵌套（subscript / superscript / nested）

$$
w_{n+1}=xe^{-w_{n}}
$$

**378.** 基础表达式与不等式（plain）

$$
(1-j)m=c-ja
$$

**379.** 分式与分式运算（fraction）

$$
\frac{p}{q}\leq a
$$

**380.** 根式与幂（superscript / root）

$$
\sqrt{\beta+\theta}^{o}
$$

**381.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
\int^{V}_{A(X)}\sum cdy
$$

**382.** 上标与指数（subscript / superscript）

$$
a=e^{4}a_{3}+4ce^{3}a_{4}
$$

**383.** 下标与基础方程（subscript）

$$
p=m_{2}(q)
$$

**384.** 复杂嵌套（superscript / root / nested）

$$
c=\sqrt{a^{2}-b^{2}}
$$

**385.** 基础表达式与不等式（plain）

$$
r=\alpha(\theta)
$$

**386.** 分式与分式运算（fraction）

$$
t=\frac{\pi}{2}
$$

**387.** 根式与幂（root）

$$
\alpha=\sqrt{2}
$$

**388.** 上下标与求和/积分（fraction / subscript / superscript / integral_sum）

$$
u(c)=\frac{1}{b-a}\int_{a}^{b}u(t)dt
$$

**389.** 上标与指数（superscript）

$$
g(x)=e^{\sin(x)}(x+\cos(x)\sin(x))
$$

**390.** 下标与基础方程（subscript）

$$
p_{1}+p_{2}=p_{3}+p_{4}
$$

**391.** 复杂嵌套（fraction / superscript / root / nested）

$$
f(x)=\frac{\sqrt{x}-2}{x-4}=\frac{u-2}{u^{2}-4}
$$

**392.** 基础表达式与不等式（plain）

$$
f+H\neq o-t
$$

**393.** 分式与分式运算（fraction）

$$
Y=g(X)=\frac{1}{X}
$$

**394.** 根式与幂（superscript / root）

$$
(\sqrt{i})^{-M}
$$

**395.** 上下标与求和/积分（fraction / subscript / superscript / integral_sum）

$$
\sum_{k=1}^{n}k=\frac{n(n+1)}{2}
$$

**396.** 上标与指数（superscript）

$$
bc=h^{2}
$$

**397.** 下标与基础方程（subscript）

$$
0\leq q_{2}
$$

**398.** 复杂嵌套（superscript / root / nested）

$$
c=\sqrt{a^{2}+b^{2}}=\sqrt{2}
$$

**399.** 基础表达式与不等式（plain）

$$
B+z=2z
$$

**400.** 分式与分式运算（fraction）

$$
a=\frac{c\sin\alpha}{\sin(\alpha+\beta)}
$$

**401.** 根式与幂（superscript / root）

$$
\sqrt{o}^{-s}(Y)
$$

**402.** 上下标与求和/积分（integral_sum）

$$
2\geq\int wdV
$$

**403.** 上标与指数（superscript）

$$
X^{3}-X^{2}-2X+1=0
$$

**404.** 下标与基础方程（subscript）

$$
t_{2n}=t_{n}
$$

**405.** 复杂嵌套（fraction / subscript / nested）

$$
h_{2}=\frac{f_{2}}{f}
$$

**406.** 基础表达式与不等式（plain）

$$
x=2\times70+3\times21+2\times15=233
$$

**407.** 分式与分式运算（fraction）

$$
k=\frac{n\pi}{L}
$$

**408.** 根式与幂（superscript / root）

$$
k^{2}\geq\sqrt{p+3}
$$

**409.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
\sum_{i=1}^{n}p_{i}=1
$$

**410.** 上标与指数（superscript）

$$
c^{2}=(a-b)^{2}+2ab
$$

**411.** 下标与基础方程（subscript）

$$
u=(u_{n})
$$

**412.** 复杂嵌套（fraction / subscript / root / nested）

$$
\beta=\frac{\beta_{1}-\beta_{2}}{\sqrt{3}}
$$

**413.** 基础表达式与不等式（plain）

$$
x(6-x)\leq2x-5
$$

**414.** 分式与分式运算（fraction / subscript）

$$
n_{s}=\frac{60f}{p}
$$

**415.** 根式与幂（root）

$$
\pi(\sqrt{n})
$$

**416.** 上下标与求和/积分（root / integral_sum）

$$
n<\int\sqrt{z}dd
$$

**417.** 上标与指数（superscript）

$$
j^{2}=-1
$$

**418.** 下标与基础方程（subscript）

$$
\theta_{0}=\pi
$$

**419.** 复杂嵌套（superscript / nested）

$$
f(x)=a^{b^{x}}
$$

**420.** 基础表达式与不等式（plain）

$$
|a+b|\leq|a|+|b|
$$


### 组员 7（编号 421–490）

**421.** 分式与分式运算（fraction）

$$
\frac{(x+3)(x-5)}{3(x-1)}>0
$$

**422.** 根式与幂（superscript / root）

$$
\sqrt{t}^{\pi b-B}
$$

**423.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
\int\limits_{a}^{a}f(x)dx=0
$$

**424.** 上标与指数（superscript）

$$
4=X^{2}
$$

**425.** 下标与基础方程（subscript）

$$
m_{n}(g_{\alpha})=m_{n}(f)
$$

**426.** 复杂嵌套（subscript / nested）

$$
u_{n}=u_{n_{0}}
$$

**427.** 基础表达式与不等式（plain）

$$
\sin(2x)=2\cdot\sin x\cdot\cos x
$$

**428.** 分式与分式运算（fraction / subscript）

$$
r_{k}=t_{k}+\frac{q}{2}
$$

**429.** 根式与幂（root）

$$
\theta<\sqrt{z}
$$

**430.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
\sum_{4=N}^{[R]}a+w
$$

**431.** 上标与指数（subscript / superscript）

$$
c_{1}=g^{k}
$$

**432.** 下标与基础方程（subscript）

$$
v=v_{i}e_{i}
$$

**433.** 复杂嵌套（superscript / root / nested）

$$
p=\sqrt{a^{2}+b^{2}-2ab\cos A}
$$

**434.** 基础表达式与不等式（plain）

$$
h=l+m+n
$$

**435.** 分式与分式运算（fraction）

$$
g(z)=\frac{az+b}{cz+d}
$$

**436.** 根式与幂（root）

$$
\sqrt{\sin\mu+o}
$$

**437.** 上下标与求和/积分（integral_sum）

$$
\sum d(s)=2a
$$

**438.** 上标与指数（superscript）

$$
(a-b-c)^{4}\geq ab-4a
$$

**439.** 下标与基础方程（subscript）

$$
F_{n}=F_{n-1}+F_{n-2}
$$

**440.** 复杂嵌套（fraction / superscript / nested）

$$
m\frac{d^{2}x}{dt^{2}}=f(x)
$$

**441.** 基础表达式与不等式（plain）

$$
x(x(xx))=(x(xx))x=(xx)(xx)
$$

**442.** 分式与分式运算（fraction）

$$
\theta\leq f+\frac{\beta}{7}
$$

**443.** 根式与幂（superscript / root）

$$
\sqrt{n}^{k+r}(N)
$$

**444.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
r=\sum_{i=k}^{\infty}a_{i}p^{i}
$$

**445.** 上标与指数（superscript）

$$
(X^{3}-1)^{2}=2
$$

**446.** 下标与基础方程（subscript）

$$
a_{i}=a_{i+n}
$$

**447.** 复杂嵌套（fraction / subscript / superscript / integral_sum / nested）

$$
\sum_{n}x^{2}(t)=\frac{\sum_{n}|X(f)|^{2}}{n}
$$

**448.** 基础表达式与不等式（plain）

$$
\beta=\cos(\theta)
$$

**449.** 分式与分式运算（fraction）

$$
z=x+\frac{1}{x}
$$

**450.** 根式与幂（root）

$$
\sqrt{-g}=t
$$

**451.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
\int(2^{x}-3e^{x})d_{x}
$$

**452.** 上标与指数（superscript）

$$
E=MC^{2}
$$

**453.** 下标与基础方程（subscript）

$$
x_{k+1}=x_{k}+\alpha_{k}p_{k}
$$

**454.** 复杂嵌套（superscript / root / nested）

$$
a=\sqrt{2}^{\sqrt{2}}
$$

**455.** 基础表达式与不等式（plain）

$$
3x-5<-2
$$

**456.** 分式与分式运算（fraction）

$$
\frac{dx}{dt}=f(x)
$$

**457.** 根式与幂（superscript / root）

$$
\sqrt{F}^{[k]}(\lambda)
$$

**458.** 上下标与求和/积分（subscript / integral_sum）

$$
\sum a_{k}\theta_{k}=0
$$

**459.** 上标与指数（superscript）

$$
\cos^{2}(x)=1-\sin^{2}(x)
$$

**460.** 下标与基础方程（subscript）

$$
u_{p}+u_{n-p}=u_{0}+u_{n}
$$

**461.** 复杂嵌套（fraction / subscript / root / nested）

$$
k_{1}=\sqrt{\frac{2}{3}}
$$

**462.** 基础表达式与不等式（plain）

$$
f(x)=4x(1-x)
$$

**463.** 分式与分式运算（fraction / superscript）

$$
1-e^{2}=\frac{p}{a}
$$

**464.** 根式与幂（root）

$$
\sqrt{xyz}=\sqrt{x}\sqrt{y}\sqrt{z}
$$

**465.** 上下标与求和/积分（integral_sum）

$$
X>\int3dS
$$

**466.** 上标与指数（superscript）

$$
x^{5}=x+1
$$

**467.** 下标与基础方程（subscript）

$$
d_{tc}=d_{a}+t_{br}
$$

**468.** 复杂嵌套（fraction / superscript / nested）

$$
E=\frac{n^{2}h^{2}}{8mL^{2}}
$$

**469.** 基础表达式与不等式（plain）

$$
V=a\cdot b\cdot c
$$

**470.** 分式与分式运算（fraction / subscript）

$$
y=y_{1}+\frac{1}{z}
$$

**471.** 根式与幂（superscript / root）

$$
\sqrt{9}^{B+P}
$$

**472.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
\int_{\sum5}^{2-S}qdz_{n}
$$

**473.** 上标与指数（superscript）

$$
x^{3}-18x-35=0
$$

**474.** 下标与基础方程（subscript）

$$
\theta_{2}=-\theta_{1}
$$

**475.** 复杂嵌套（fraction / subscript / superscript / integral_sum / nested）

$$
f(s)=\sum_{n=0}^{\infty}\frac{a(n)}{n^{s}}
$$

**476.** 基础表达式与不等式（plain）

$$
f(0)=f(1)=x
$$

**477.** 分式与分式运算（fraction）

$$
X=-\frac{p}{e}
$$

**478.** 根式与幂（superscript / root）

$$
x^{2}-x\sqrt{5}+1
$$

**479.** 上下标与求和/积分（fraction / subscript / superscript / integral_sum）

$$
f(x)=\sum_{k=1}^{+\infty}\frac{1}{k}\sin(k^{2}x)
$$

**480.** 上标与指数（superscript）

$$
\sin^{2}x+\cos^{2}x=1
$$

**481.** 下标与基础方程（subscript）

$$
q=k_{i}-k_{d}
$$

**482.** 复杂嵌套（fraction / superscript / root / nested）

$$
\sin\theta=\frac{y}{\sqrt{x^{2}+y^{2}}}
$$

**483.** 基础表达式与不等式（plain）

$$
Y-y\leq-P
$$

**484.** 分式与分式运算（fraction）

$$
p=\frac{1}{\theta+1}
$$

**485.** 根式与幂（root）

$$
\sqrt{n-\gamma}
$$

**486.** 上下标与求和/积分（subscript / superscript / integral_sum）

$$
f(x)=\sum_{n=0}^{\infty}w^{n}s(2^{n}x)
$$

**487.** 上标与指数（superscript）

$$
x^{2}+3m=3i
$$

**488.** 下标与基础方程（subscript）

$$
\log_{b}(b)=1
$$

**489.** 复杂嵌套（fraction / superscript / nested）

$$
0=\frac{d^{2}y}{dx^{2}}
$$

**490.** 基础表达式与不等式（plain）

$$
\sin(nx)=0
$$


## 交付

每个组员交一个 zip：`member1.zip` … `member7.zip`，内部文件名为 `1.png` … `490.png`。
收齐后把所有图片放到服务器同一个目录，再按编号导入并生成 `photo_test` manifest。

服务器导入命令（项目根目录执行；可重复 `--zip`）：

```bash
PYTHONPATH=src envs/cv-eval/.venv/bin/python scripts/import_photo_test_490.py \
  --zip member1.zip --zip member2.zip --zip member3.zip --zip member4.zip \
  --zip member5.zip --zip member6.zip --zip member7.zip
```

脚本会校验 1–490 每号恰好一张图，生成 `data/manifests/photo_test.jsonl`、
`data/photo_test/fingerprint.json` 和 `data/processed/images/photo_test/`；
不会改动 CROHME 主 fingerprint。导入后运行 `CONFIRM=E2 scripts/run_phase5_e2.sh`。
