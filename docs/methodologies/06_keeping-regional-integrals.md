# 06. Keeping regional integrals

Why does a pointwise bound not keep a regional integral, and which published mechanisms keep it? This page covers the least-squares projection, the tightened bound, the running budget and validate-and-restore, and says what each keeps and what it gives up. The proposed recovery is on [page 07](07_certified-conservative-recovery.md).

## 1. Why the bound is not enough

A region $`R_k`$ has integral $`M_k(u) = \sum_{i \in R_k} w_i u_i`$ and weight $`W_k`$ (see [page 01](01_problem-and-guarantees.md)). The second requirement is $`\lvert M_k(\hat u) - M_k(u) \rvert \le \tau`$. Pointwise errors of at most $`\varepsilon`$ only give

```math
\lvert M_k(\hat u) - M_k(u) \rvert \le \varepsilon \, W_k
```

and the tolerance is $`\tau = 0.01 \, \varepsilon W`$, a hundredth of that. Errors of one sign add. A bound on the raw data alone did not keep a derived quantity within its tolerance in a reported study of scientific data reduction ([Lee et al. 2022](#ref-lee)). Error-bounded compressors are silent about regional integrals.

A margin of the tolerance is kept for arithmetic. Let $`\delta`$ be the decoder tolerance (the difference allowed between what encoder and decoder compute), $`\sigma`$ the floating-point slack per unit weight and $`W_{\max}`$ the largest regional weight. The tolerance left for the mechanisms is

```math
\tau' = \tau - (\delta + \sigma) \, W_{\max}
```

![Errors of one region of eight values under four mechanisms: projection after decoding breaks the pointwise bound on one value; tightened bound, running budget and restore keep both (illustrative tolerance).](../svg/regional-integrals.svg)

## 2. Least-squares integral projection

**Idea.** Correct the decoded field after decoding by the smallest change that restores the integrals. This equality-constrained least-squares correction is the limit of the conservation update studied for physical learned models ([Hansen et al. 2023](#ref-hansen)), here applied to an error-bounded base. With $`v`$ the base reconstruction and $`b_k`$ the target of region $`k`$:

```math
\min_{x} \; \tfrac12 \sum_i w_i (x_i - v_i)^2 \quad \text{subject to} \quad M_k(x) = b_k \text{ for every } k
```

For disjoint regions the solution is a uniform shift per region:

```math
x_i = v_i + \frac{b_k - M_k(v)}{W_k}, \qquad i \in R_k
```

**Targets.** The source integrals are quantized with step $`2\tau'`$: $`\kappa_k = \operatorname{rint}(M_k(u)/2\tau')`$ and $`b_k = 2\tau' \kappa_k`$, so $`\lvert b_k - M_k(u) \rvert \le \tau'`$. The integers $`\kappa_k`$ are coded in a side stream (differenced against the base, or along the regions).

**Guarantee and its limit.** The integral lies within $`\tau`$ (the encoder checks its own decode). The pointwise bound is lost: the base gives $`\lvert v_i - u_i \rvert \le \varepsilon`$, and the shift is at most $`\varepsilon + \tau'/W_k`$, so the corrected error can reach $`2\varepsilon + \tau'/W_k`$. It is included to show what the integrals cost when the bound is given up. **Base:** Lorenzo at the full $`\varepsilon`$. **Where it fails:** the shift is uniform over a region whatever the structure inside, so it may move values of a smooth part to repair an error elsewhere, and it introduces a jump at every region border. **Engine:** `teselado.conserve_baselines.LsqProjectionCodec` (id `lsq-projection`). The matrix marks it as not guaranteeing the bound.

## 3. Tightened pointwise bound

**Idea.** If every value is accurate enough, every integral is too. Run the base codec at a smaller bound. It is the simplest instance of deriving a pointwise bound from the tolerance of a quantity of interest ([Jiao et al. 2022](#ref-jiao)); MGARD derives such bounds for linear quantities through operator norms ([Ainsworth et al. 2019](#ref-ainsworth), [Gong et al. 2023](#ref-gong)). For a decode $`y`$ with $`\lvert y_i - u_i \rvert \le \varepsilon_t`$:

```math
\lvert M_k(y) - M_k(u) \rvert \le \sum_{i \in R_k} w_i \lvert y_i - u_i \rvert \le \varepsilon_t W_k
```

```math
\varepsilon_t = \min\left(\varepsilon, \frac{\tau'}{W_{\max}}\right)
```

so $`\varepsilon_t W_k \le \tau'`$ in every region. Both guarantees follow from the base codec's own bound, with no assumption about errors and no extra stream.

**The price is rate.** With $`\tau = 0.01 \, \varepsilon W`$ and regions of equal weight, the base runs at a bound about a hundred times finer than asked. Under the high-resolution approximation of a uniform quantizer each halving of the step costs about one more bit per value, so a factor of a hundred suggests six to seven bits more where that approximation holds. It is an estimate of order, not a prediction. The bound is also pessimistic: it is attained only when every error of a region has the same sign. **Where it fails:** the heaviest region sets the bound of all, so a domain of very unequal weights pays for light regions. **Engine:** `teselado.conserve_baselines.TightenedBoundCodec` (id `tightened-bound`).

## 4. Running budget of the regional error

**Idea.** Allot the error while coding: after each value, the region's accumulated error is known, and the next value may use what remains. This is the strategy of [Jiao et al. 2022](#ref-jiao) for regional quantities, applied by the engine to the weighted integral. Values are visited in order (C order on grids, Morton order on meshes), predicted by the Lorenzo stencil from reconstructed values. For value $`i`$ of region $`k`$, let $`e_k`$ be the sum of $`w (\hat u - u)`$ over earlier values, $`r_i`$ the remaining weight of the region including $`w_i`$, and $`\sigma_v`$ the value slack:

```math
\beta_i = \min\left(\frac{\tau' - \lvert e_k \rvert}{r_i}, \varepsilon_\gamma\right), \qquad \varepsilon_\gamma = 2^{-\gamma} \varepsilon', \qquad \varepsilon' = \varepsilon - \delta - \sigma_v
```

The decoder cannot recompute $`\beta_i`$, which depends on source values, so it is rounded down to a level of a geometric ladder of base $`\rho`$ and the level is transmitted:

```math
m_i = \min \{ m \ge 0 : \varepsilon_\gamma \rho^{-m} \le \beta_i \}, \qquad q_i = \operatorname{rint}\left(\frac{u_i - p_i}{2 \varepsilon_\gamma \rho^{-m_i}}\right), \qquad \hat u_i = p_i + 2 \varepsilon_\gamma \rho^{-m_i} q_i
```

**Guarantee.** Pointwise, $`\lvert \hat u_i - u_i \rvert \le \varepsilon_\gamma \rho^{-m_i} \le \varepsilon`$. For the integral, if $`\lvert e_k \rvert \le \tau'`$ before value $`i`$ then, since $`r_i \ge w_i`$:

```math
\lvert e_k + w_i (\hat u_i - u_i) \rvert \le \lvert e_k \rvert + \frac{w_i}{r_i} \left(\tau' - \lvert e_k \rvert\right) \le \tau'
```

In the figure above, the permitted error of the first values equals that of the tightened bound and widens along the region, because errors that cancel leave budget unspent.

The absolute value matters. The formula printed in the source uses the signed accumulated error, which permits twice the tolerance for the last value when the error is near $`-\tau'`$; the released code of the authors uses the absolute value ([SZ3 quantity-of-interest branch](#ref-szqoi)), as the engine does.

**Parameters.** $`\rho = 2`$; the engine tries $`\gamma = 0, 1, \ldots`$ on the whole field and keeps the shortest payload; `early_share` 1 is the paper's rule, and the product runs 2 (double the bound while more than half of the region's weight remains), chosen on validation fields. **Where it fails:** it can only shape the error by visiting order; it pays for the stream of levels and is tied to its first-order predictor. **Engine:** `teselado.conserve_baselines.RunningBudgetCodec` (id `running-budget`).

## 5. Validate and restore

**Idea.** Compress with the base, decompress, find the regions out of tolerance, and store source values exactly until they are inside. This is the validation and correction step of QPET ([Liu et al. 2025](#ref-liu)); related work checks and corrects any compressor against stated requirements ([Tyree et al. 2026](#ref-tyree)). With base bound $`\varepsilon_b`$, base decode $`y`$, $`d_i = w_i (y_i - u_i)`$ and $`E_k = \sum_{i \in R_k} d_i`$, the values of a failing region are ranked by $`d_i`$ in the direction of $`E_k`$, and the smallest number $`n_k`$ of leading values is restored for which the rest passes:

```math
n_k = \min \left\{ n : \left\lvert \sum_{j \gt n} d_{(j)} \right\rvert \le \tau' \right\}
```

```math
\hat u_i = \begin{cases} u_i & i \in S \\ y_i & \text{otherwise} \end{cases}
```

where $`S`$ collects the first $`n_k`$ ranked values of every region. Then $`\lvert \hat u_i - u_i \rvert \le \varepsilon_b \le \varepsilon`$ outside $`S`$, zero on $`S`$, and every region passes. **Base bound search.** A finer base costs more bits but needs fewer restorations, so the engine tries $`\varepsilon_b = \varepsilon' \, 2^{-\gamma}`$ for half steps of $`\gamma`$ and keeps the shortest payload. **Guarantee:** by measurement of the decoded field, so it holds even if the base error analysis were wrong, provided its pointwise bound holds. **Where it fails:** a region whose error is spread over many small contributions needs many exact values, each at full source precision; the correction cannot be a cheap shift. **Engine:** `teselado.conserve_baselines.RestoreCodec` (id `restore`).

## 6. Side by side

| Mechanism | Pointwise bound | Region integrals | Where it spends |
|---|---|---|---|
| Least-squares projection | lost (up to about twice $`\varepsilon`$) | kept | targets per region |
| Tightened bound | kept | kept | finer quantization of every value |
| Running budget | kept | kept | levels per value and finer steps where the budget shrinks |
| Validate and restore | kept | kept | exact values |

Other related lines keep sums by construction but do not meet this problem: rounding that keeps totals and constraint layers on model outputs give no pointwise bound against the source, and bound-preserving limiters assume an exact cell average ([Zhang and Shu 2010](#ref-zhang)). None of these statements says which price is lowest on a field. That is measured, and the values are in `data/derived/matrix.json` and on the Benchmark page of the site.

## References

- <a id="ref-ainsworth"></a>M. Ainsworth, O. Tugluk, B. Whitney et al. Multilevel techniques for compression and reduction of scientific data: quantitative control of accuracy in derived quantities. SIAM Journal on Scientific Computing, 2019. [doi:10.1137/18M1208885](https://doi.org/10.1137/18M1208885)
- <a id="ref-gong"></a>Q. Gong, J. Chen, B. Whitney et al. MGARD: a multigrid framework for high-performance, error-controlled data compression and refactoring. SoftwareX, 2023. [arXiv:2401.05994](https://arxiv.org/abs/2401.05994)
- <a id="ref-hansen"></a>D. Hansen, D. C. Maddix, S. Alizadeh et al. Learning physical models that can respect conservation laws. ICML, 2023. [arXiv:2302.11002](https://arxiv.org/abs/2302.11002)
- <a id="ref-jiao"></a>P. Jiao, S. Di, H. Guo et al. Toward quantity-of-interest preserving lossy compression for scientific data. Proceedings of the VLDB Endowment, 2022. [doi:10.14778/3574245.3574255](https://doi.org/10.14778/3574245.3574255)
- <a id="ref-lee"></a>J. Lee, Q. Gong, J. Choi et al. Error-bounded learned scientific data compression with preservation of derived quantities. Applied Sciences, 2022. [doi:10.3390/app12136718](https://doi.org/10.3390/app12136718)
- <a id="ref-liu"></a>J. Liu, P. Jiao, K. Zhao et al. QPET: a versatile and portable quantity-of-interest-preservation framework for error-bounded lossy compression. Proceedings of the VLDB Endowment, 2025. [doi:10.14778/3742728.3742739](https://doi.org/10.14778/3742728.3742739)
- <a id="ref-szqoi"></a>SZ3 developers. SZ3, branch for quantity-of-interest error control. Source code, 2024. [qoi_error_control](https://github.com/szcompressor/SZ3/tree/qoi_error_control)
- <a id="ref-tyree"></a>J. Tyree, R. Underwood, C. Bouvier et al. Compression safeguards: building trust into lossy data compression. Geoscientific Model Development, 2026. [doi:10.5194/gmd-19-11265-2026](https://doi.org/10.5194/gmd-19-11265-2026)
- <a id="ref-zhang"></a>X. Zhang, C.-W. Shu. On maximum-principle-satisfying high order schemes for scalar conservation laws. Journal of Computational Physics, 2010. [doi:10.1016/j.jcp.2009.12.030](https://doi.org/10.1016/j.jcp.2009.12.030)
