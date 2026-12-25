# 04. Patch dictionaries

How can a small block of a field be described by a few numbers, and how do those descriptions still keep a pointwise bound? This page covers patch principal components, shape-gain vector quantization and Legendre patch fits, and the residual step they share.

A patch coder cuts a regular array into blocks of $`P`$ values per axis, so a block holds $`D = P^d`$ values in $`d`$ dimensions. Each method builds a prediction $`p`$ of the block from a few stored numbers. The difference is then quantized with bins of width $`2\varepsilon`$, as on [page 02](02_prediction-and-entropy-coding.md):

```math
q_i = \operatorname{rint}\left(\frac{u_i - p_i}{2\varepsilon}\right), \qquad \hat u_i = p_i + 2\varepsilon q_i, \qquad \lvert u_i - \hat u_i \rvert \le \varepsilon
```

This is what makes the bound hold whatever the basis, codebook or polynomial is. A poor description costs bits in the residual, not accuracy. The three methods differ only in how they make $`p`$.

The patch means are quantized with step $`2\varepsilon`$, their codes are differenced over the grid of patches by the Lorenzo rule and entropy coded (`teselado.codecs.residual.encode_means`). Partial patches at the edges are padded with zeros for the fit and the mean, and only the real values enter the residual.

![One patch described three ways: coefficients on principal directions, a gain and a codeword, and a polynomial fit, each followed by the same residual quantizer (schematic).](../svg/patch-dictionaries.svg)

## 1. Patch principal components

**Idea.** Learn from training fields the directions along which blocks vary most, and store for every block its mean and coordinates on the leading directions. This is principal component analysis of patches. For a given rank, the truncated singular value decomposition is the best approximation of a matrix in the Frobenius norm ([Eckart and Young 1936](#ref-eckart)); tensor compressors of scientific data use the multiway form of the same argument ([Ballester-Ripoll et al. 2020](#ref-tthresh)). That norm is an average error, so the pointwise bound comes only from the residual.

Let $`X \in \mathbb{R}^{n_p \times D}`$ hold $`n_p`$ training patches, one per row, each with its own mean removed. The decomposition and the basis are

```math
X = U \Sigma V^{\top}, \qquad B = V_{[:, 1:k_{\max}]}
```

The columns of $`B`$ are the right singular vectors in order of decreasing singular value, and $`k_{\max}`$ is the largest number of components kept. For a new patch $`x`$ with decoded mean $`\hat m`$, and $`B_k`$ the first $`k`$ columns of $`B`$:

```math
c = \operatorname{rint}\left(\frac{B_k^{\top}(x - \hat m \mathbf{1})}{s}\right), \qquad p = \hat m \mathbf{1} + s \, B_k c, \qquad s = \gamma \, \varepsilon P
```

$`c`$ are the integer coefficient codes, $`s`$ the coefficient step and $`\gamma`$ a step factor. The factor $`P`$ keeps the effect of coefficient rounding comparable across patch sizes.

**Encoder steps.** For each field, try every number of components $`k \in \{0, 1, 2, 4, 8, 16, 32\}`$ up to the maximum of the state and every factor $`\gamma \in \{0.5, 1, 2, 4\}`$, and keep the pair whose coefficient and residual streams are shortest; the pair is written in two bytes. **Decoder steps.** Rebuild $`p`$ from the means and codes, then add the residual.

**Parameters.** Defaults $`P = 8`$ and at most 32 components. The product chooses $`P`$ among 4, 8, 16 and 32, the largest the engine takes, on validation fields at each bound, and fits on 64 training fields. The basis is shared state; its SHA-256 is recorded in every description, and its size is reported apart from the payload. **Cost:** a singular value decomposition to fit; a matrix product to decode. **Where it fails:** a linear fixed basis represents what the training fields contained and loses efficiency when a test field leaves their span; block boundaries are not coupled. It holds no integral. The floating-point product $`B_k c`$ may round differently between libraries, so the codec is not marked bit-exact and checks its own decode. **Engine:** `teselado.codecs.pod.PatchPcaCodec` (id `patch-pca`).

## 2. Shape-gain vector quantization

**Idea.** Vector quantization replaces a block by the index of its nearest codebook entry ([Gray 1984](#ref-gray)). A codebook that must cover both pattern and amplitude wastes entries, so the two are separated: the gain $`g`$ is the Euclidean norm of the mean-removed patch and is quantized as a number, and the shape (the unit vector) is coded as an index into a codebook of unit vectors.

With $`z = x - \hat m \mathbf{1}`$, $`g = \lVert z \rVert_2`$, unit codewords $`e_1, \ldots, e_K`$ and $`K = 2^b`$:

```math
\hat g = \operatorname{rint}\left(\frac{g}{\varepsilon P}\right), \qquad j^{\star} = \operatorname{arg\,max}_{j} \langle z, e_j \rangle, \qquad p = \hat m \mathbf{1} + \hat g \, \varepsilon P \, e_{j^{\star}}
```

Here $`b`$ is the number of bits of an index and $`j^{\star}`$ the chosen codeword. For unit codewords the largest inner product picks the nearest codeword, since $`\lVert z/g - e_j \rVert_2^2 = 2 - 2 \langle z, e_j \rangle / g`$. A patch whose gain code is zero has no shape, and its index is not written. Ties go to the lowest index.

**Training.** The codebook is trained on unit-norm, mean-removed patches. The generalised Lloyd algorithm alternates assigning each vector to its nearest code and replacing each code by the mean of its cell, steps that never raise the average distortion:

```math
a(v) = \operatorname{arg\,min}_{j} \lVert v - e_j \rVert_2^2, \qquad e_j = \frac{1}{\lvert a^{-1}(j) \rvert} \sum_{v \in a^{-1}(j)} v
```

Splitting grows the codebook from one code (the mean) by doubling: each code $`e`$ becomes $`e + \delta`$ and $`e - \delta`$ with a small random perturbation $`\delta`$, then 30 Lloyd iterations follow; an empty cell is re-seeded from the shape farthest from its own code. At the end the codes are normalised to unit norm, so the inner-product rule is the nearest-codeword rule. The result is a local optimum that depends on the seed (`teselado.quantize.lloyd`).

**Parameters.** Defaults $`P = 8`$ and $`b = 8`$. The product chooses $`P`$ among 4, 8 and 16 and $`b`$ among 6, 8, 10 and 12, on validation fields at each bound. The codebook ($`K \times P^d`$ double-precision numbers) is counted apart. **Streams:** patch means, gain codes, shape indices of nonzero-gain patches, residual. A frequent shape gets a short code. **Where it fails:** a patch that mixes two learned patterns is represented by the nearer one and pays for the other in the residual; the fit is refused when the training set holds fewer non-constant patches than codes. It has no notion of integrals and refuses meshes and point clouds. **Engine:** `teselado.codecs.shapegain.ShapeGainVqCodec` (id `shape-gain-vq`).

## 3. Legendre polynomial patch fits

**Idea.** A field that is smooth within a small patch is well described by a low-degree polynomial, which needs no training data. The method fits to every patch a tensor product of Legendre polynomials of a degree chosen per patch. The polynomials $`\mathrm{L}_n`$ are orthogonal on $`(-1, 1)`$ with unit weight ([DLMF, chapter 18](#ref-dlmf)) and follow the recurrence

```math
(n+1) \, \mathrm{L}_{n+1}(x) = (2n+1) \, x \, \mathrm{L}_n(x) - n \, \mathrm{L}_{n-1}(x), \qquad \mathrm{L}_0 = 1, \ \mathrm{L}_1 = x
```

The basis of degree $`g`$ holds the products of one polynomial per axis with degrees from 0 to $`g`$. On a finite set of equally spaced points the columns are not orthogonal, so the engine orthonormalises them by modified Gram-Schmidt, applied twice, in a fixed order; a numerically dependent column is set to zero. With $`Q \in \mathbb{R}^{n \times M}`$ the orthonormal design, $`n`$ values in the patch, $`M`$ basis functions and $`v`$ the patch values:

```math
a = Q^{\top} v, \qquad \hat a = \operatorname{rint}\left(\frac{a}{\Delta}\right), \qquad p = \Delta \, Q \hat a, \qquad \Delta = \frac{\varepsilon \sqrt{n}}{4}
```

A polynomial of degree at most $`g`$ is reproduced exactly by $`Q Q^{\top} v`$. If the coefficient errors are independent and uniform, the per-value root mean square is about $`0.07 \, \varepsilon \sqrt{M}`$, or $`0.36 \, \varepsilon`$ for the 25 coefficients of degree 4 in two dimensions, so the residual codes are mostly zero. The step sets the rate, never the bound.

**Choice of the degree.** The degree of each patch goes into a side stream, lowered where the patch has fewer points than coefficients. The first pass picks each patch alone by the empirical entropy of its codes. Two further passes price each candidate by static models built from the other patches, charging 20 bits for a symbol no other patch uses. The encoder finally compares this with every uniform degree, priced with the real coder, so the result is never longer than the best single degree, apart from the degree stream. The decoder repeats none of this.

**Domains.** On a grid the patches are blocks. On a mesh or point cloud they are leaves of a k-d tree with at most $`P^2`$ points, with coordinates mapped to $`[-1, 1]`$ by the bounding box of the leaf and the degree capped by the point count. This makes it one of the few patch coders for unstructured domains. **Parameters:** $`P = 8`$, $`g_{\max} = 4`$ by default; the product chooses $`P`$ among 4, 8, 16 and 32 on validation fields at each bound. No fitted state. **Where it fails:** a polynomial cannot follow a discontinuity; fits are discontinuous across patch borders; the choice of degree is greedy, with no guarantee of the smallest size. **Engine:** `teselado.codecs.legendre.LegendreCodec` (id `legendre`).

## References

- <a id="ref-dlmf"></a>NIST. Digital Library of Mathematical Functions, chapter 18: orthogonal polynomials. 2026. [dlmf.nist.gov/18](https://dlmf.nist.gov/18)
- <a id="ref-eckart"></a>C. Eckart, G. Young. The approximation of one matrix by another of lower rank. Psychometrika, 1936. [doi:10.1007/BF02288367](https://doi.org/10.1007/BF02288367)
- <a id="ref-gray"></a>R. M. Gray. Vector quantization. IEEE ASSP Magazine, 1984. [doi:10.1109/MASSP.1984.1162229](https://doi.org/10.1109/MASSP.1984.1162229)
- <a id="ref-tthresh"></a>R. Ballester-Ripoll, P. Lindstrom, R. Pajarola. TTHRESH: tensor compression for multidimensional visual data. IEEE Transactions on Visualization and Computer Graphics, 2020. [arXiv:1806.05952](https://arxiv.org/abs/1806.05952)
