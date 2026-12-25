# 07. Certified conservative recovery

How can a codec keep a pointwise bound and the integral of every region at once? This page covers the conserving offsets on the residual grid, the box-constrained projection for bases without a grid, the guarantees with their conditions, what they cost in bits, and where the method cannot act. It is Tesela's own proposal. The published ways are on [page 06](06_keeping-regional-integrals.md).

## 1. The idea

A uniform quantizer of a residual leaves a freedom: where its grid lies. Moving the grid by less than one step changes which way each value is rounded, and so moves the summed error of a region, while every value stays within half a step of its source. The layer picks, region by region, a grid position whose summed error is within the tolerance. It sits over an error-bounded base codec.

A base has a residual grid when every value it does not store separately decodes to $`p_i + s q_i`$, with $`p_i`$ a prediction the decoder can rebuild without the codes, $`q_i`$ an integer and $`s = 2\varepsilon_q`$ the step, $`\varepsilon_q`$ being the bound the base runs at. Lorenzo, the patch coders, the learned coders and the tessellation have it. ZFP, SPERR, SZ3 through its library and lossless coding do not.

![Sawtooth of the summed error of a region of three values against the offset of the grid, with a tolerance band and ten offsets; the offsets inside the band conserve the region.](../svg/conserving-offsets.svg)

## 2. The error budget

A guarantee on several platforms must leave room for their differences. With $`\mu = \max_i \lvert u_i \rvert + \varepsilon`$, the slack of one value is $`\sigma_v = 2^{-24}\mu + 8 \cdot 2^{-52}\mu`$ and the slack of the sums per unit weight is $`\sigma = 2^{-24}\mu + (n_{\max} + 8) 2^{-52} \mu`$, where $`n_{\max}`$ is the largest number of values in a region; the terms in $`2^{-24}`$ apply to single-precision sources. With $`\delta`$ the decoder tolerance and $`W_{\max}`$ the largest region weight:

```math
\varepsilon = \varepsilon_q + \delta + \sigma_v, \qquad \tau' = \tau - (\delta + \sigma) W_{\max}
```

The encoder refuses when $`\varepsilon_q \le 0`$ or $`\tau' \le 0`$ (`teselado.certify`). The default decoder tolerance is $`\delta = \min(10^{-6}\,\mathrm{span}, 10^{-3}\varepsilon)`$.

## 3. Offsets and their errors

The layer shifts the grid by one of $`K`$ offsets, centred so that one is zero:

```math
o_j = \left(j - \lfloor K/2 \rfloor\right) \frac{s}{K}, \qquad j = 0, \ldots, K-1
```

With $`r_i = u_i - p_i`$ the residual, the decoded residual and the region error at offset $`j`$ are

```math
v_i(j) = s \operatorname{rint}\left(\frac{r_i - o_j}{s}\right) + o_j, \qquad E_k(j) = \sum_{i \in R_k} w_i \left(v_i(j) - r_i\right)
```

Each value is within $`s/2`$ of its residual for every offset, so the pointwise error does not depend on the choice. An offset conserves region $`k`$ when $`\lvert E_k(j) \rvert \le \tau'`$. As the offset slides, $`E_k`$ rises with slope $`W_k`$ while every value keeps its grid line, and drops by $`w_i s`$ where value $`i`$ changes its nearest line: the sawtooth of the figure. In the figure, $`s = 1`$, the residuals are 0.15, 0.55 and 0.80, $`T = 0.15`$, and three of the ten offsets conserve.

The number of offsets is

```math
K = \left\lfloor \frac{\varepsilon_q W_{\max}}{\tau'} \right\rfloor + 1
```

A worked number: with $`\tau = 0.01\,\varepsilon W`$ and regions of equal weight, $`\varepsilon_q W_{\max} / \tau'`$ is a little above 100, so $`K`$ is just over 100.

## 4. Why a conserving offset exists

Fix a region with weights $`w_i \gt 0`$ of sum $`W`$, a step $`s`$ and a tolerance $`T \gt 0`$, and let $`e_{ij} = v_i(j) - r_i`$.

**Mean over the offsets.** The errors of one value at the $`K`$ offsets are residues spaced $`s/K`$ apart modulo $`s`$, so their mean is at most $`s/(2K)`$ in magnitude. Summed with the weights, the mean of $`E(j)`$ over $`j`$ is at most $`Ws/(2K)`$.

**Step between neighbours.** $`e_{i,j+1} - e_{ij}`$ is congruent to $`s/K`$ modulo $`s`$ and at most $`s`$, so it equals $`s/K`$ or a negative value. Hence $`E(j+1) - E(j) \le Ws/K`$ for every $`j`$, cyclically.

**Existence.** The claim is

```math
K \ge \frac{sW}{2T} \quad \text{gives} \quad \lvert E(j) \rvert \le T \text{ for some } j
```

Outline: the mean is at most $`T`$, so the values $`E(j)`$ are not all above $`T`$ nor all below $`-T`$. If none lay in the band, some would be below $`-T`$ and some above $`T`$. Going round the cycle from one below, the first index above $`T`$ is reached by a step larger than $`2T`$, but every step is at most $`Ws/K \le 2T`$. $`\square`$

The constant cannot be lowered: if $`K \lt sW/(2T)`$, take every residual equal to $`s/(2K)`$; then every $`\lvert e_{ij} \rvert \ge s/(2K)`$ with a common sign, so $`\lvert E(j) \rvert \ge Ws/(2K) \gt T`$ for all $`j`$.

**Conditions of the theorem.** One functional per region (the step argument follows one number round a cycle); a quantizer that the codec exposes; and a prediction that does not depend on the offset (a prediction fed back from shifted values would change the residuals). It assumes nothing about the data beyond finiteness, or about the weights beyond positivity. The existence statement was not found in the searches made for Tesela, which is a statement about the searches and not a proof of priority. The ingredients are older: shifted quantizers per block for hiding a message ([Chen and Wornell 2001](#ref-chen)), rounding that keeps totals by one threshold ([Cont and Heidari 2014](#ref-cont)) and dither theory ([Lipshitz et al. 1992](#ref-lipshitz)).

## 5. Choosing an offset: encoder

A region usually has several conserving offsets. The choice is free for the encoder, since the decoder reads only the index. The encoder prices each candidate by the symbols that change when the codes of the region change (under a difference coder, those of its successors too; this set of positions is $`\mathcal{A}_k`$) plus the index:

```math
j_k = \operatorname{arg\,min}_{j : \lvert E_k(j) \rvert \le \tau'} \left[ \sum_{x \in \mathcal{A}_k} -\log_2 \pi_x(j) - \log_2 \frac{c_j + \eta}{\sum_{j'} c_{j'} + \eta K} \right]
```

$`\pi_x(j)`$ is the probability of the symbol that position $`x`$ takes under offset $`j`$, from a smoothed histogram of the current symbols; $`c_j`$ counts other regions using index $`j`$ and $`\eta = 0.02`$. At most four passes run over the regions. The static price is an estimate, so the encoder then measures three assignments with the base's own residual coder (plain or classed) and keeps the smallest payload: every region on its conserving offset closest to the centre, every region on the conserving offset with the smallest $`\lvert E_k(j) \rvert`$, and the best pass.

Then $`q_i = \operatorname{rint}((r_i - o_{j_k})/s)`$ go into the base's residual stream, and the indices $`j_k`$ form one last stream, the shorter of an entropy-coded form and a packed form of $`\lceil \log_2 K \rceil`$ bits each (absent when $`K = 1`$).

## 6. Decoder and certificate

The decoder rebuilds the prediction with the base, reads the codes and indices, and evaluates one line in double precision:

```math
v_i = p_i + \left(s q_i + o_{j_k}\right), \qquad i \in R_k
```

There is no iteration and no multiplier on which two platforms would have to agree. It refuses a count above the limit, a missing or extra stream, a wrong length and an index outside $`0, \ldots, K-1`$. The header carries a CRC-32 of its own beside one for every stream.

The certificate is a computation: before a description leaves the encoder, it is decoded in the encoder's process and every value is checked against $`\varepsilon`$ and every region integral against $`\tau`$. A violation stops the encoder.

**Across platforms.** If a platform computes a prediction $`\tilde p`$ with $`\lvert \tilde p_i - p_i \rvert \le \delta`$, then the codes and indices are the same integers everywhere and

```math
\lvert \tilde v_i - u_i \rvert \le \delta + \varepsilon_q = \varepsilon - \sigma_v \le \varepsilon
```

```math
\left\lvert \sum_{i \in R_k} w_i (\tilde v_i - u_i) \right\rvert \le \tau' + \delta W_k \le \tau - \sigma W_{\max} \le \tau
```

The condition on $`\delta`$ matters for a learned base: its predictions are computed in double precision ([page 05](05_learned-tokenizers.md)). For Lorenzo the prediction is zero and the codes are integers.

## 7. What the offsets cost

The index takes at most $`\lceil \log_2 K \rceil`$ bits per region, up to padding: with $`K = 101`$, 7 bits per region, about 0.027 bits per value for a region of 256 values. The offsets also change the codes. Two statements hold. The payload is never above that of the smallest-error assignment (all three are measured). Where the zero offset conserves every region, it is also never above the base at $`\varepsilon_q`$ plus a constant index stream. Neither says that the choice is optimal: the passes are a local search on an estimate.

Under the usual high-resolution model of a uniform quantizer, the tightened bound of page 06 pays about $`\log_2(\varepsilon_q W_{\max} / \tau') \le \log_2 K`$ bits per value, while the offsets pay at most that per region. This is a model, not a theorem.

## 8. Without a residual grid: the projection

A black-box base exposes no grid, a constraint on three functionals cannot be met by one index, and very tight tolerances would need too many offsets. The layer then keeps a share $`\beta \in (0, 1)`$ of the bound for a correction: the base runs at $`\varepsilon_q = \varepsilon - \beta\varepsilon - \delta - \sigma_v`$, the region integrals are sent quantized as $`b_k = 2\tau' \operatorname{rint}(M_k(u)/2\tau')`$, and the decoder moves the base reconstruction $`v^0`$ inside a box of half-width $`a_i = \beta\varepsilon`$ (zero where the base stored the value exactly):

```math
\min_{v} \tfrac12 \sum_{i \in R_k} w_i (v_i - v^0_i)^2 \quad \text{subject to} \quad \sum_{i \in R_k} w_i v_i = b_k, \; \lvert v_i - v^0_i \rvert \le a_i
```

The optimality conditions give a clipped shift with one multiplier $`\lambda_k`$ per region:

```math
v_i = v^0_i + \operatorname{clip}(\lambda_k, -a_i, a_i), \qquad \sum_{i \in R_k} w_i \operatorname{clip}(\lambda_k, -a_i, a_i) = b_k - M_k(v^0)
```

The left side is nondecreasing and piecewise linear, so for one functional the root is found by sorting the box half-widths and interpolating, without iteration. A region is feasible when the target is reached with a margin $`\delta`$ on every half-width; otherwise the encoder refines the values whose base error has the sign of the gap (up to three levels), and a region that no level repairs stores its values exactly. An anchor (region means sent first) helps fields with a near-constant background. The pointwise bound holds for any multiplier, because clipping returns a number in $`[-a_i, a_i]`$.

The same projection also runs with three functionals (integral and first moments about the weighted centre) by a damped semismooth Newton iteration.

## 9. Parameters, cost and where it cannot act

| Parameter | Default | Acts on |
|---|---|---|
| base | Lorenzo; any registered error-bounded codec | both |
| mechanism | automatic: offsets if the base has a grid, one functional and $`K \le 4096`$; else projection | selects |
| $`K`$ | the count above; explicit values up to 65,536 | offsets |
| $`\beta`$ | chosen per field among 0.02, 0.035, 0.05, 0.08, 0.12, 0.16 | projection |
| anchor | chosen per field | projection |
| regions | blocks of 16 per axis, k-d leaves, or given labels | both |

**Cost.** One base encode, $`O(NK)`$ for the region errors and at most four pricing passes; the decoder costs one base decode plus $`O(N)`$. The projection costs $`O(N \log N)`$ for one functional. **Where it cannot act:** a tolerance at or below what the decoder tolerance alone can move in the heaviest region; offsets on a base with no residual grid or a feedback prediction, or with three functionals; a region left without a conserving offset at an explicit $`K`$ (the encoder names it); quantities other than the integrals of the fixed regions (unions not given, nonlinear quantities).

**Engine.** `teselado.certify.CertifiedCodec` (id `certified`) with `teselado.offsets`; the matrix also runs it by projection (`certified-projection`), and over SZ3 and the set-field tokenizer.

## References

- <a id="ref-chen"></a>B. Chen, G. W. Wornell. Quantization index modulation: a class of provably good methods for digital watermarking and information embedding. IEEE Transactions on Information Theory, 2001. [dsp-group.mit.edu](https://dsp-group.mit.edu/wp-content/uploads/2024/11/QuantizationIndexMod.pdf)
- <a id="ref-cont"></a>R. Cont, M. Heidari. Optimal rounding under integer constraints. 2014. [arXiv:1501.00014](https://arxiv.org/abs/1501.00014)
- <a id="ref-lipshitz"></a>S. P. Lipshitz, R. A. Wannamaker, J. Vanderkooy. Quantization and dither: a theoretical survey. Journal of the Audio Engineering Society, 1992. [rochester.edu (PDF)](https://hajim.rochester.edu/ece/sites/zduan/teaching/ece472/reading/Lipshitz_1992.pdf)
