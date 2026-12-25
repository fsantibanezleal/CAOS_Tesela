# 09. Measures and statistics

How is one method compared with another? This page covers what is measured on each field, how values are summarized over fields, how uncertainty and differences are tested, and what the acceptance criteria mean. No measured value is stated here; they are in `data/derived/matrix.json` and on the Benchmark page of the site.

## 1. What runs on one field

The same pipeline runs every method on the same held-out fields, with one release of the engine, and no number is taken from another publication. Each held-out field is encoded into one description at each bound. The description is written to bytes, read back, parsed and decoded, which is what a reader of a stored file would run. The errors are computed against the source array, and the rate is counted on the streams of that same description. A method that states the pointwise bound and leaves it stops the evaluation of the case, naming the field. The code is in `data-pipeline/pipeline/stages/evaluate.py`.

![One held-out field becomes a record; the fields of each run are resampled together to give the median of a cell and its 95 percent interval (illustrative values).](../svg/measures.svg)

## 2. Measures

**Rate.** The bits per value of the streams, $`\mathcal{R} = \lvert\mathfrak{D}\rvert / N`$. A rate without its bound means nothing, so every rate is stated with its case and bound, and rates are never pooled across bounds.

**The two guarantees** are reported as multiples of their limits:

```math
\rho_{\varepsilon} = \frac{\max_i \lvert u_i - \hat u_i \rvert}{\varepsilon}, \qquad \rho_{\tau} = \max_k \frac{\lvert M_k(\hat u) - M_k(u) \rvert}{\tau}
```

A value above one is a violation. Both are measured for every method, including those that promise nothing, so a reader sees what a plain pointwise bound does to the integrals. The engine functions are `teselado.metrics.max_err_over_eps` and `teselado.metrics.integral_error_over_tau`.

**Error inside the bound**, none of it guaranteed:

```math
\mathrm{rel}_2(u, \hat u) = \left( \frac{\sum_i (u_i - \hat u_i)^2}{\sum_i u_i^2} \right)^{1/2}
```

```math
\mathrm{PSNR} = 20 \log_{10} \mathrm{span} - 10 \log_{10} \left( \frac1N \sum_i (u_i - \hat u_i)^2 \right)
```

Both count values and not area, so on the sphere grid the rows near the poles, and on a mesh the fine cells around an airfoil, weigh as much as wide cells elsewhere. The quadrature-weighted relative error weighs each squared difference by $`w_i`$:

```math
\mathrm{rel}_{2,w} = \left( \frac{\sum_i w_i (u_i - \hat u_i)^2}{\sum_i w_i u_i^2} \right)^{1/2}
```

The span is that of the training fields, so PSNR cannot compare two cases.

**Physical consistency.** A spectral measure reads the radial power spectrum on the index grid (grids and sphere grid only):

```math
\mathrm{Sp}_u(\nu) = \frac{1}{n_\nu} \sum_{\mathrm{rint}(\lvert\mathbf{k}\rvert) = \nu} \left\lvert \mathcal{F}[u - \bar u](\mathbf{k}) \right\rvert^2, \qquad \nu = 0, \ldots, \lfloor n_{\min}/2 \rfloor
```

where $`\mathcal{F}`$ is the discrete Fourier transform, $`\mathbf{k}`$ an integer wavenumber vector, $`n_\nu`$ the number of wavenumbers rounding to $`\nu`$, $`\bar u`$ the mean and $`n_{\min}`$ the shortest side. The summary measure is the share of wavenumbers, from the longest wave, that stays within one percent of the source spectrum (a limit used for cosmological power spectra, [Jin et al. 2020](#ref-jin)):

```math
\nu_{1\%} = \frac{\max \{ \nu : \lvert \mathrm{Sp}_{\hat u}(\nu') - \mathrm{Sp}_u(\nu') \rvert \le 0.01 \, \mathrm{Sp}_u(\nu') \text{ for } 1 \le \nu' \le \nu \}}{\lfloor n_{\min}/2 \rfloor}
```

It is 0 when the first wavenumber already departs and 1 when every one holds, and it is not defined on a mesh, which has no index grid. The per-field record holds both relative errors (`rel_l2` and `rel_l2_weighted`), PSNR and this share (`spectrum_kept`), and the exported case bundles carry the radial spectra themselves. The pointwise bound does not exclude smoothing or added noise, which the spectrum shows.

**How the residual was coded.** A method that codes its residual by regions records the number of entropy tables it kept, the number of leaves of the map that assigns them, and the bits of the map and of the symbols (`residual_classes`). The two parts add up to the residual stream, so the record shows what the map costs and when a single table was enough. A single table has no map, and its map bits are zero in the plain form.

**Prefix certificates.** For prefix level $`q`$ the pipeline counts the values above their bound and takes the tightness of each leaf $`n`$:

```math
V^{(q)} = \# \{ i : \lvert u_i - \hat u^{(q)}_i \rvert \gt B^{(q)}_i + 10^{-9}\varepsilon \}, \qquad \theta^{(q)}_n = \frac{B^{(q)}_n}{\max_{i \in n} \lvert u_i - \hat u^{(q)}_i \rvert}
```

Violations show whether a certificate is true and tightness whether it is useful. A units check also tests that each decoded field is finite, lies within one value range of the source on either side and is not constant when the source varies.

## 3. Medians and intervals

The unit of evidence is the independent run (a simulation or trajectory, a draw, a time step of a subsampled reanalysis, one volume). Fields of one simulation resemble each other, and counting them separately would overstate the evidence. The rate of a method on a case is the median over the held-out fields, and its 95 percent percentile interval comes from 2000 bootstrap resamples ([Efron 1979](#ref-efron)) of the runs with a fixed seed (0): as many runs as there are, drawn with replacement, all fields of each drawn run pooled. With $`m^{*}_{b}`$ the median of resample $`b`$ and $`Q_p`$ the percentile $`p`$:

```math
\left[ Q_{2.5}(m^{*}_{1}, \ldots, m^{*}_{2000}), \; Q_{97.5}(m^{*}_{1}, \ldots, m^{*}_{2000}) \right]
```

A case made of one volume has one run, so there is no interval over runs; its range over the fields (blocks of the volume) describes that volume alone and is labelled so (`data-pipeline/pipeline/stats.py`). Largest errors are reported as the maximum over the fields of a cell, never as a median, because a guarantee is about its worst value.

## 4. Paired comparisons

A cell is one method on one case at one bound. A comparison of methods $`A`$ and $`B`$ over the fields $`f`$ coded by both is the median of the ratios of their payloads:

```math
\mathrm{ratio}(A, B) = \operatorname{median}_{f} \frac{\mathrm{bits}_A(f)}{\mathrm{bits}_B(f)}
```

Its test is the two-sided Wilcoxon signed-rank test ([Wilcoxon 1945](#ref-wilcoxon)) on one pair per run, formed from the mean payload of the paired fields of run $`g`$ with field set $`\mathcal{I}_g`$:

```math
d_g = \frac{1}{\lvert \mathcal{I}_g \rvert} \sum_{f \in \mathcal{I}_g} \left( \mathrm{bits}_A(f) - \mathrm{bits}_B(f) \right)
```

With fewer than two paired runs there is no $`p`$ value, and when every pair is equal $`p = 1`$. The significance level is 0.01. No correction for multiple comparisons is applied, and a test is read only where an acceptance criterion asks for it. A worked number: with nine runs, the smallest two-sided value is $`2/2^9 \approx 0.004`$, when every run favours the same method. If only the run with the smallest difference disagrees, the value is $`4/2^9 \approx 0.008`$, still under the level; if the disagreement ranks second, it is $`6/2^9 \approx 0.012`$ and the level is missed.

## 5. Acceptance criteria

The limits of the certified recovery against Lorenzo and the tightened bound, and those of the tessellation's rate and prefixes, were set after a trial on synthetic fields and before any field of the cases was coded. The criteria on the coding by regions, on the price of the integrals, on the offsets against the projection and on the source of the gain were written later, from measurements on validation fields, and before the full run. No limit moved after a measurement.

**What was read before the full run.** Some held-out fields were coded earlier, and a reader should weigh the criteria with that. An earlier recovery, by projection, was measured on every held-out field of the ten cases together with the least-squares projection and the tightened bound, and Lorenzo on eight of the cases; its rate broke the 1.05 limit on the eight cases at $`10^{-2}`$, on four at $`10^{-3}`$ and on five at $`10^{-4}`$, and the offsets were designed after that. The projection's parameters were designed while reading up to twelve held-out fields of the radiative layer, and an earlier tessellation was measured on the same twelve. The methods implemented at the time were run on all thirty-six of those fields on four occasions, to test the code of the experiments, and once on the new held-out fields of the cavity, where that recovery broke the limit at $`10^{-3}`$ too. The first set-field networks were run on four held-out fields of each of four cases, which led to a change of how their inputs are scaled and to a new training. The held-out fields of the radiative layer and of the cavity were coded with Lorenzo, SZ3 and ZFP to see how alike the fields of one run are, which made the run the unit of evidence. Checks of the code and the notebooks have applied the final methods to some held-out fields, and nothing was changed because of them. A first full run measured every row of the radiative layer, Darcy, diffusion-reaction and ERA5, and part of those of AirfRANS, on all their held-out fields. An independent review of the measurement then found that the engine gave SPERR the sides of an array in the wrong order and that the parameters of the tuned rows were chosen at $`10^{-3}`$ alone. Those records were discarded and the cases are measured again; the criteria and their limits stayed as they were.

Parameters that depend on a case are chosen on at most 16 validation fields, at each bound apart: the row of a bound runs with the values whose median rate over those fields was the smallest at that bound. Candidates within 0.5 percent of the smallest are tied, and the tie goes to the smaller model, then to the smaller patch and, for the order of a mesh, to the space-filling curve.

| Subject | Criterion |
|---|---|
| Certified recovery | pointwise bound and integrals held on the CPU decoder, the graphics card and in the browser |
| Certified recovery | median rate ratio over Lorenzo at most 1.05, and at most 0.70 over the tightened bound, on every case and bound |
| Certified recovery | ratio at most 1.10 over the same offsets chosen for rate alone, on each of the 6 counted cases at $`10^{-3}`$ and $`10^{-4}`$; stated with no limit elsewhere |
| Certified recovery | ratio below 1 over the recovery by projection on at least 9 of 10 cases at each bound |
| Recovery over Lorenzo coded by regions | both guarantees, and ratio at most 1 over plain Lorenzo on at least 8 of 10 cases at each bound |
| Lorenzo coded by regions | never longer than plain Lorenzo, and at most 0.90 of it on at least 3 of 6 counted cases at each bound |
| Tessellation | ratio at most 0.90 over the set-field tokenizer with $`p \lt 0.01`$, on at least 4 of 6 counted cases at each bound |
| Tessellation | at least half of its gain over Lorenzo given by the coding by regions with no learned part, on at least 4 of 6 counted cases at $`10^{-3}`$ and $`10^{-4}`$ |
| Tessellation | less than half of its descriptions of the counted cases keep a learned symbol, at each bound |
| Tessellation and its recovery | no prefix value above its bound; median tightness at most 1.25 |
| Methods that state a bound | every value within $`\varepsilon`$ on every cell |

The six counted cases are the radiative layer, Darcy, shallow water, diffusion-reaction, cavity and mesh. **What a failed criterion means.** A miss is stated with its number. It does not change the limit and does not remove the row from the tables. A criterion is also not met when a row or platform it needs has not been measured, a cell has failed, or a case, bound or row that the registry of cases declares is absent from the matrix, among the cases and bounds it reads; its sentence says what is missing and names the absent cases. A large rate ratio on a nearly empty field is read with the difference in bits per value beside it.

A method that does not apply to a case is shown with the reason, not left out. A learned method without a released model, or a tuned method without a validated value, is reported as not measured.

## 6. Times

Encode and decode times are wall-clock times of one call on the processor, taken once per field and bound and summarized by the median. They are indicative: they depend on load, frequency and libraries, and can only separate methods that differ by an order of magnitude. No criterion reads them.

## References

- <a id="ref-efron"></a>B. Efron. Bootstrap methods: another look at the jackknife. The Annals of Statistics, 1979. [doi:10.1214/aos/1176344552](https://doi.org/10.1214/aos/1176344552)
- <a id="ref-jin"></a>S. Jin, P. Grosset, C. M. Biwer et al. Understanding GPU-based lossy compression for extreme-scale cosmological simulations. IPDPS, 2020. [doi:10.1109/IPDPS47924.2020.00021](https://doi.org/10.1109/IPDPS47924.2020.00021)
- <a id="ref-wilcoxon"></a>F. Wilcoxon. Individual comparisons by ranking methods. Biometrics Bulletin, 1945. [doi:10.2307/3001968](https://doi.org/10.2307/3001968)
