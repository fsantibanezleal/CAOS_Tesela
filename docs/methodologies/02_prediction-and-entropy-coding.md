# 02. Prediction and entropy coding

How can a field be written as small integers that keep a pointwise bound, and how are those integers turned into bytes? This page covers the lossless reference, the Lorenzo predictor, the entropy coder, its variant with several tables, and SZ3.

Most of these methods share one step, the error-bounded residual. A predictor $`p`$ is built from information that the decoder also holds. The difference $`u - p`$ is quantized with bins of width $`2\varepsilon`$:

```math
q_i = \operatorname{rint}\left(\frac{u_i - p_i}{2\varepsilon}\right), \qquad \hat u_i = p_i + 2\varepsilon q_i, \qquad \lvert u_i - \hat u_i \rvert \le \varepsilon
```

Here $`q_i`$ is the integer code, $`\operatorname{rint}`$ rounds to the nearest integer, and the bound follows from $`\lvert \operatorname{rint}(z) - z \rvert \le 1/2`$. The quality of $`p`$ does not affect the bound. It only changes how large the integers are, and therefore how many bits they cost. A worked number: with $`\varepsilon = 0.1`$ and a residual of 0.47, the code is $`\operatorname{rint}(2.35) = 2`$, the decoded residual is 0.4 and the error is 0.07.

The engine adds a safeguard for every codec. The encoder decodes its own streams, and any value still outside $`\varepsilon`$ (for instance after the cast to single precision) is stored exactly, with its index, in an `escapes` stream (`teselado.codecs.base.Codec.encode`).

![A four-cell Lorenzo stencil, a number line split into quantizer bins of width two eps, and a symbol histogram turned into coded bytes (schematic).](../svg/prediction-coding.svg)

## 1. Lossless reference

**Idea.** A rate has meaning only against what the data cost without loss. The reference applies the Zstandard compressor ([Collet and Kucherawy 2021](#ref-collet)) to the raw floating-point bytes of a field. It returns the source bit for bit, so it meets every bound and every integral tolerance, and it fixes the upper end of the rate scale.

Let $`b(u)`$ be the little-endian byte string of the $`N`$ values with $`\beta`$ bits per value, and $`\mathcal{Z}`$ the Zstandard compression map:

```math
\hat u = b^{-1}\left(\mathcal{Z}^{-1}\left(\mathcal{Z}(b(u))\right)\right) = u
```

```math
\mathcal{R} = \frac{8 \, \lvert\mathcal{Z}(b(u))\rvert}{N}, \qquad \mathrm{CR} = \frac{\beta}{\mathcal{R}}
```

Here $`\lvert\cdot\rvert`$ counts bytes, $`\mathcal{R}`$ is in bits per value and $`\mathrm{CR}`$ is the compression ratio. A general lossless coder gains little on floating-point physical data: sign and exponent bytes repeat, but low mantissa bytes of a numerical solver vary from value to value. A study of error-controlled compression reports average factors of 1.1 to 1.3 for GZIP on its climate, particle and hurricane data ([Tao et al. 2017](#ref-tao)); this concerns other data and another compressor, and only places the order of magnitude.

**Encoder and decoder.** One stream holds the compressed bytes. The decoder refuses a frame that does not decompress or whose length differs from $`N\beta/8`$ bytes, so a truncated stream does not decode silently to a wrong field. **Parameters:** the level, 19 by default, not tuned. **Domains:** all. **Limit:** it cannot use the permission that the bound gives, and it has no structure (no prediction, no prefix). **Engine:** `teselado.codecs.external.ZstdCodec` (id `zstd`).

## 2. Lorenzo predictor

**Idea.** The Lorenzo predictor ([Ibarria et al. 2003](#ref-ibarria)) estimates a value from the values at the other corners of the small cube that precedes it in scan order. It is exact for any field that is a sum of functions that each omit one coordinate, so it is exact for affine fields in two or more dimensions. With $`v`$ the values already known and zero outside the grid, the predictions for one, two and three dimensions are:

```math
p_i = v_{i-1}
```

```math
p_{i,j} = v_{i,j-1} + v_{i-1,j} - v_{i-1,j-1}
```

```math
\begin{aligned}
p_{i,j,k} ={}& v_{i,j,k-1} + v_{i,j-1,k} + v_{i-1,j,k} - v_{i,j-1,k-1}
\\ &- v_{i-1,j,k-1} - v_{i-1,j-1,k} + v_{i-1,j-1,k-1}
\end{aligned}
```

The engine applies the predictor to integer codes, the order of operations published as dual quantization ([Tian et al. 2020](#ref-tian)). Each value is quantized first:

```math
c_i = \operatorname{rint}\left(\frac{u_i}{2\varepsilon}\right), \qquad \hat u_i = 2\varepsilon \, c_i, \qquad \lvert u_i - \hat u_i \rvert \le \varepsilon
```

The symbols are then the differences of the codes along every axis in turn, $`r = \Delta_1 \Delta_2 \cdots \Delta_d \, c`$, where $`\Delta_a`$ is the first difference along axis $`a`$ and $`d`$ the number of dimensions. This equals $`c_i - p_i`$ with the stencils above applied to $`c`$, and the inverse is a cumulative sum along each axis. All of it is integer arithmetic, so encoder and decoder agree exactly and no error accumulates along the scan.

A worked number with $`\varepsilon = 0.5`$: the values 10.2, 11.4 (first row) and 12.1, 13.6 (second row) become the codes 10, 11 and 12, 14. The symbols are 10, 1, 2 and 1. Cumulative sums along both axes give the codes back.

**Encoder steps.** Quantize to codes; take differences; entropy-code them; decode and store any value outside $`\varepsilon`$. **Decoder steps.** Entropy-decode; cumulative sum along each axis; multiply by $`2\varepsilon`$; cast; write the stored values over the result.

**Guarantee.** The pointwise bound, from the quantizer and the escape stream. **Parameters:** none (order 1). A value of $`\lvert u \rvert / 2\varepsilon`$ above $`2^{52}`$ is refused, because integers are no longer exact in double precision. **Cost:** linear in $`N d`$. **Where it fails:** a field that varies at the grid scale by more than $`2\varepsilon`$ gives wide symbol distributions; a difference in $`d`$ dimensions combines $`2^d`$ rounding errors, so the predictor amplifies the rounding as $`d`$ grows. It keeps no integral and offers no coarse decode. On a mesh or point cloud the values are scanned along a Morton (space-filling) curve ([Burstedde et al. 2011](#ref-burstedde)) with the one-dimensional stencil. **Engine:** `teselado.codecs.lorenzo.LorenzoCodec` (id `lorenzo`), with `teselado.quantize.dual_quantize`.

## 3. The entropy coder

**Idea.** Integers that are mostly near zero need fewer bits than their storage type. The engine codes them with an asymmetric numeral system under a static table of the symbol counts of that field ([Bamler 2022](#ref-bamler)), through the `constriction` library. The table is fitted to the field being coded, which is what makes the stage adaptive, and it is part of the payload.

For symbol $`s`$ with count $`n_s`$ and empirical probability $`\pi_s = n_s / N`$, the coded size is close to

```math
L \approx - \sum_s n_s \log_2 \pi_s \quad \text{bits, plus the table}
```

A worked number: a stream in which 70 percent of the symbols are 0, and 15 percent each are 1 and -1, has an entropy of about 1.18 bits per symbol.

**Steps.** The encoder writes the distinct symbols and their counts, then the coded words. The decoder reads the table and recovers the symbols. **Where it fails:** one table charges every region at the average spread. **Engine:** `teselado.entropy.encode_ints` and `decode_ints`.

## 4. Residual coded by regions

**Idea.** A field with a sharp front, or with a quiet region next to a turbulent one, has small symbols in one place and large ones in another. This variant keeps the predictor and the quantizer of section 2, so the decoded values and the bound do not change. It changes the entropy stage: $`C`$ static tables (classes) and a tree over the array that names the class of every region. The mechanism comes from lossless image coding ([Matsuda et al. 2005](#ref-matsuda)); the pruning and the clustering under an entropy cost follow [Chou, Lookabaugh and Gray 1989](#ref-chou). It is not claimed as new.

The quantity to be minimised is the size of the map plus the symbols:

```math
L = L_{\mathrm{map}} + \sum_{c=1}^{C} \sum_{i \in S_c} -\log_2 P_c(x_i)
```

$`S_c`$ is the set of values under the leaves of class $`c`$, $`x_i`$ the symbol of value $`i`$, $`P_c`$ the symbol distribution of class $`c`$, and $`L_{\mathrm{map}}`$ counts the split flags and leaf classes. With $`P_c`$ and the leaf-class frequencies $`\kappa_c`$ fixed, a pass from the finest cells upwards finds the best tree. The cost of node $`n`$ as one leaf is

```math
M(n) = \min_{c} \left( \sum_{i \in n} -\log_2 P_c(x_i) - \log_2 \kappa_c \right)
```

and the least cost $`J(n)`$ of the subtree at $`n`$ is $`M(n)`$ at the finest level and otherwise

```math
J(n) = 1 + \min\left( M(n), \sum_{n' \in \mathrm{ch}(n)} J(n') \right)
```

where $`\mathrm{ch}(n)`$ are the children of $`n`$ and the added 1 is the split flag. A node is split only when its children are strictly cheaper.

**Encoder steps.** Start the classes by quantiles of the mean symbol magnitude; then up to 8 rounds of: estimate the smoothed, clipped table of each class, prune, re-read classes, stop when no cell changes. The engine runs this from two starts, with 2, 4 and 8 classes, over the codes and over their differences, also writes one table over the codes, and keeps the payload with the fewest bytes. The plain table over the differences is always a candidate, so the result is never longer than that of section 2. **Decoder steps.** Read the tree and the leaf classes, decode one block per class, undo the differences. It does no search.

**Parameters.** `residual_coding="adaptive"` on `LorenzoCodec` (default `"plain"`). The tree is binary in one dimension, quad in two and oct in three, with finest cells of side 16 in one dimension and 4 otherwise; a payload names at most 64 classes. **Where it fails:** it cannot improve a prediction, only the price of its errors; on a field with uniform symbol statistics the map is overhead and the plain form is kept; encoding takes much longer. The search is local and can stop away from the global minimum of $`L`$. **Engine:** `teselado.residual_coding.encode_codes`.

## 5. SZ3: interpolation and Lorenzo

**Idea.** SZ3 is a modular framework for prediction-based error-bounded compression ([Liang et al. 2022](#ref-liang)). The interpolation predictor ([Zhao et al. 2021](#ref-zhao)) predicts the field from coarse to fine: points on a sparse lattice come first, points halfway between them are predicted from the known ones along one dimension after another, and the stride is halved until every point is coded. With stride $`h`$ and reconstructed values $`v`$:

```math
p_i = \tfrac12 \left( v_{i-h} + v_{i+h} \right)
```

```math
p_i = -\tfrac{1}{16} v_{i-3h} + \tfrac{9}{16} v_{i-h} + \tfrac{9}{16} v_{i+h} - \tfrac{1}{16} v_{i+3h}
```

The first is linear and the second is the not-a-knot cubic spline through four known points at the midpoint. Each prediction is quantized as at the top of this page, $`v_i = p_i + 2\varepsilon q_i`$, and $`v_i`$ feeds the finer strides. Both sides compute $`p_i`$ from the same values, so the bound holds at every point and errors do not accumulate across levels.

Interpolation tends to win at loose bounds and Lorenzo at tight bounds on rough data ([Zhao et al. 2021](#ref-zhao)). The library tunes both on a sample of the data and keeps the better one ([SZ3 guide](#ref-sz3guide)).

**Encoder and decoder.** The engine runs the library in absolute mode at $`\varepsilon`$ with its default algorithm, keeps the stream as opaque bytes, decodes it and escapes any violation. **Guarantee:** the pointwise bound of the library, checked and not assumed. **Parameters:** on a grid only the bound. A mesh or a point cloud is handed over as a one-dimensional sequence, along a Morton (space-filling) curve or in the order in which the file stores the nodes (`value_order`); the product chooses between the two on validation fields at each bound. **Where it fails:** no statement about region sums (errors of neighbouring points are correlated through shared coarse values); no progressive decode through this interface; no residual that the engine can re-code. On a mesh array neighbours are usually but not always spatial neighbours, in either order. The decode is not treated as bit-exact across library builds. **Engine:** `teselado.codecs.external.Sz3Codec` (id `sz3`), over the `pysz` package ([card](../frameworks/05_pysz/pysz.md)).

## References

- <a id="ref-bamler"></a>R. Bamler. Understanding entropy coding with asymmetric numeral systems (ANS): a statistician's perspective. 2022. [arXiv:2201.01741](https://arxiv.org/abs/2201.01741)
- <a id="ref-burstedde"></a>C. Burstedde, L. C. Wilcox, O. Ghattas. p4est: scalable algorithms for parallel adaptive mesh refinement on forests of octrees. SIAM Journal on Scientific Computing, 2011. [doi:10.1137/100791634](https://doi.org/10.1137/100791634)
- <a id="ref-chou"></a>P. A. Chou, T. Lookabaugh, R. M. Gray. Optimal pruning with applications to tree-structured source coding and modeling. IEEE Transactions on Information Theory, 1989. [doi:10.1109/18.32124](https://doi.org/10.1109/18.32124)
- <a id="ref-collet"></a>Y. Collet, M. Kucherawy. Zstandard compression and the 'application/zstd' media type. IETF RFC 8878, 2021. [rfc-editor.org/rfc/rfc8878](https://www.rfc-editor.org/rfc/rfc8878)
- <a id="ref-ibarria"></a>L. Ibarria, P. Lindstrom, J. Rossignac, A. Szymczak. Out-of-core compression and decompression of large n-dimensional scalar fields. Computer Graphics Forum, 2003. [doi:10.1111/1467-8659.00681](https://doi.org/10.1111/1467-8659.00681)
- <a id="ref-liang"></a>X. Liang, K. Zhao, S. Di et al. SZ3: a modular framework for composing prediction-based error-bounded lossy compressors. IEEE Transactions on Big Data, 2022. [arXiv:2111.02925](https://arxiv.org/abs/2111.02925)
- <a id="ref-matsuda"></a>I. Matsuda, N. Ozaki, Y. Umezu et al. Lossless coding using variable block-size adaptive prediction optimized for each image. EUSIPCO, 2005. [doi:10.5281/zenodo.38993](https://doi.org/10.5281/zenodo.38993)
- <a id="ref-sz3guide"></a>SZ3 developers. SZ3 advanced guide. Repository documentation, 2026. [advanced-guide.md](https://github.com/szcompressor/SZ3/blob/master/docs/advanced-guide.md)
- <a id="ref-tao"></a>D. Tao, S. Di, Z. Chen et al. Significantly improving lossy compression for scientific data sets based on multidimensional prediction and error-controlled quantization. IPDPS, 2017. [arXiv:1706.03791](https://arxiv.org/abs/1706.03791)
- <a id="ref-tian"></a>J. Tian, S. Di, K. Zhao et al. cuSZ: an efficient GPU-based error-bounded lossy compression framework for scientific data. 2020. [arXiv:2007.09625](https://arxiv.org/abs/2007.09625)
- <a id="ref-zhao"></a>K. Zhao, S. Di, M. Dmitriev et al. Optimizing error-bounded lossy compression for scientific data by dynamic spline interpolation. IEEE ICDE, 2021. [doi:10.1109/ICDE51399.2021.00145](https://doi.org/10.1109/ICDE51399.2021.00145)
