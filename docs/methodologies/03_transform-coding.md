# 03. Transform coding

How does a method that rewrites blocks or whole arrays in another basis keep a pointwise bound? This page covers ZFP in fixed-accuracy mode and SPERR, and explains why a transform coder needs more than coefficient quantization to promise a maximum error.

A predictive coder (see [page 02](02_prediction-and-entropy-coding.md)) quantizes the error of each value against a prediction, so the bound of each value follows from the quantizer. A transform coder is different. It writes the field as a combination of basis functions, so that most of the variation falls into a few coefficients. Each reconstructed value is then a weighted sum of many coefficient errors:

```math
\hat u_i - u_i = \sum_{j} \left(W^{-1}\right)_{ij} \left(\tilde y_j - y_j\right)
```

Here $`y = W u`$ are the coefficients of the field, $`\tilde y`$ their quantized values and $`W`$ the transform. Quantizing coefficients with a given step controls the energy of the error well but not the largest error at one point. The two methods on this page close that gap in different ways: ZFP derives a worst-case bound in advance, and SPERR measures the error afterwards and corrects the points that miss.

![A field, its transform coefficients with the large ones first, the coded coefficients, and the outlier correction at the points that miss the tolerance (schematic).](../svg/transform-coding.svg)

## 1. ZFP, fixed accuracy

**Idea.** ZFP ([Lindstrom 2014](#ref-lindstrom)) compresses an array in independent blocks. An array of dimension $`d`$ is cut into blocks of $`4^d`$ values, padded at the boundaries. The values of a block share one exponent and become signed integers. A separable, nearly orthogonal transform, related to the discrete cosine transform, removes correlation along each axis. The coefficients are reordered from low to high sequency, converted to a negabinary representation, and written bit plane by bit plane from the most significant one, with group tests that spend few bits on coefficients that are still zero ([zfp documentation](#ref-zfpdocs)).

Let $`X`$ be a block after conversion to the common exponent and $`T`$ the four-point decorrelating transform. The separable transform applies $`T`$ along every axis:

```math
Y = X \times_1 T \times_2 T \cdots \times_d T
```

$`\times_a`$ is the product along axis $`a`$ and $`Y`$ the block of coefficients. The library evaluates it with a lifting scheme that uses integer additions and shifts, so no floating-point multiplication is involved. Decoding applies the inverse along the axes in reverse.

Truncation has three modes: a fixed number of bits per block (fixed rate), a fixed number of bit planes (relative error control) and fixed accuracy, which Tesela uses. The rate of the first mode is

```math
\mathcal{R} = \frac{\mathrm{maxbits}}{4^d}
```

In fixed accuracy, the lowest bit plane kept is set from the tolerance $`t`$:

```math
m = \lfloor \log_2 t \rfloor, \qquad \lvert u_i - \hat u_i \rvert \le 2^{m} \le t \quad \text{for all } i
```

$`m`$ is the exponent of the lowest kept plane. The engine passes $`t = \varepsilon`$. A worked number: for $`t = 0.001`$, $`m = -10`$ and $`2^{-10} \approx 0.00098`$.

**Guarantee and what it rests on.** The bound is a-priori: it is derived from the worst case of truncation and of the inverse transform, before any data are seen. It rests on the library and on the arithmetic of its decode. Two consequences follow, as the documentation states. The bound is not tight, especially for three and four dimensions, so the observed maximum error is typically well below $`\varepsilon`$ and part of the permitted error goes unused. A tolerance below the machine epsilon relative to the largest value of a block cannot be guaranteed. The engine reports the measured maximum error, and the escape stream of the base class covers any value that would still violate the bound in the decoded type.

**Encoder steps.** Cut into blocks; common exponent; transform; reorder; write bit planes down to plane $`m`$. **Decoder steps.** Read the planes; invert the transform; restore the exponent. **Parameters:** on a grid only the tolerance; the block side 4 and the transform are fixed by the format. On a mesh also the order of the values, chosen as for SZ3 ([page 02](02_prediction-and-entropy-coding.md)). **Cost:** linear in the number of values, with a small constant, and blocks are independent.

**Where it fails.** No prediction crosses a block boundary, so correlation between neighbouring blocks is not used. Noise at the grid scale spreads energy over all coefficients. Truncation of low bit planes can bias the errors, which affects region sums even while the pointwise bound holds. It gives no statement about region integrals and exposes no residual that the engine can re-code. On a mesh or point cloud the values are passed as a one-dimensional sequence, along a Morton curve or in the order of the file, so a block of four may hold values that are far apart in space.

**Engine.** `teselado.codecs.external.ZfpCodec` (id `zfp`), over `zfpy` ([card](../frameworks/06_zfpy/zfpy.md)).

## 2. SPERR, wavelets with outlier correction

**Idea.** SPERR ([Li et al. 2023](#ref-li)) applies a biorthogonal wavelet transform (the CDF 9/7 filter pair) to the array, codes the coefficients with an embedded set-partitioning coder of the SPECK family using an arbitrary real quantization step, reconstructs, finds the points that miss the tolerance, and codes corrections for exactly those points.

Let $`\mathcal{Q}_q`$ be the quantization with step $`q`$. The first stage produces

```math
y = W u, \qquad \tilde y = \mathcal{Q}_q(y), \qquad \tilde u = W^{-1} \tilde y
```

The outliers are the points where this first reconstruction misses the tolerance $`t`$:

```math
O = \{ i : \lvert u_i - \tilde u_i \rvert \gt t \}
```

For each of them the correction $`\rho_i = u_i - \tilde u_i`$ is coded to within $`t`$ by a second significance coder that halves bit-plane thresholds until all corrections are within tolerance. With $`\hat\rho_i`$ the decoded correction, zero outside $`O`$, the decoded field is

```math
\hat u_i = \tilde u_i + \hat\rho_i, \qquad \lvert u_i - \hat u_i \rvert \le t
```

The bound holds by construction: outside $`O`$ the first stage already meets it, and inside $`O`$ the remaining error is $`\lvert \rho_i - \hat\rho_i \rvert \le t`$.

The step $`q`$ trades the two stages. A coarse step spends few bits on coefficients and leaves many outliers, each of which costs a position and a value. A fine step does the opposite. The published example reports outlier shares of 0.8, 2.5 and 4.5 percent of the points for steps of $`1.3t`$, $`1.5t`$ and $`1.7t`$ on one field ([Li et al. 2023](#ref-li)). The authors compare methods with an accuracy gain

```math
G = \log_2 \frac{\sigma}{E} - \mathcal{R}
```

where $`\sigma`$ is the standard deviation of the data, $`E`$ the root mean square error and $`\mathcal{R}`$ the rate in bits per value. It is a mean-error measure and is not the criterion of Tesela, which fixes the maximum error and compares rates.

**Guarantee and what it rests on.** The bound is in the arithmetic of the library; the engine checks it in the source type and escapes any violation, as for the other external codecs. **Encoder steps.** Transform; code coefficients; reconstruct; find outliers; code corrections. **Decoder steps.** Decode coefficients; inverse transform; add corrections.

**Parameters.** The engine calls SPERR through the HDF5 filter of `hdf5plugin` in point-wise absolute mode at $`\varepsilon`$, with the whole array as one chunk and its sides given in the order of the array (`side_order`); the other settings are the library defaults ([hdf5plugin](#ref-hdf5plugin), [card](../frameworks/07_hdf5plugin/hdf5plugin.md)). **Cost:** linear for the transform; the set-partitioning coder visits significance over the bit planes, so its cost grows as the tolerance tightens, and the encoder reconstructs the field once for the outliers.

**Where it fails.** It runs only on two- and three-dimensional arrays (regular or latitude-longitude grids) with every axis of at least 2 values; on a one-dimensional array, a mesh or a point cloud the engine raises a not-applicable error. It holds no region integral and provides no prediction or residual for the integral wrappers. The filters have global support within a chunk, so one region of the field cannot be decoded on its own. A coefficient prefix would decode at lower accuracy, but the engine does not expose it.

**Engine.** `teselado.codecs.external.SperrCodec` (id `sperr`).

## 3. What the two share

Both are libraries used as they are, with the bound given in their own native form and no tuning beyond it, except the order of the values on a mesh. Both are checked after decoding, and any value outside $`\varepsilon`$ is stored exactly. Neither tells a consumer anything about the total over a region. That needs one of the mechanisms of [page 06](06_keeping-regional-integrals.md) or the recovery of [page 07](07_certified-conservative-recovery.md). The measured rates and errors of both are in `data/derived/matrix.json` and on the Benchmark page of the site.

## References

- <a id="ref-hdf5plugin"></a>hdf5plugin developers. hdf5plugin documentation: information on the bundled filters. 2026. [hdf5plugin.readthedocs.io](https://hdf5plugin.readthedocs.io/en/stable/information.html)
- <a id="ref-li"></a>S. Li, P. Lindstrom, J. Clyne. Lossy scientific data compression with SPERR. IPDPS, 2023. [doi:10.1109/IPDPS54959.2023.00104](https://doi.org/10.1109/IPDPS54959.2023.00104)
- <a id="ref-lindstrom"></a>P. Lindstrom. Fixed-rate compressed floating-point arrays. IEEE Transactions on Visualization and Computer Graphics, 2014. [doi:10.1109/TVCG.2014.2346458](https://doi.org/10.1109/TVCG.2014.2346458)
- <a id="ref-zfpdocs"></a>zfp developers. zfp 1.0.1 documentation: algorithm and compression modes. 2023. [zfp.readthedocs.io](https://zfp.readthedocs.io/en/release1.0.1/modes.html)
