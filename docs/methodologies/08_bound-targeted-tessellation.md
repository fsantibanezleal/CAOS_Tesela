# 08. Bound-targeted tessellation

How are learned symbols spent where a field needs them, chosen for the field and the bound, with a certified bound on every prefix? This page covers the tree of patches, the pruning by coded bits, the guard over fixed tilings, the certified prefix bounds, the certified recovery over the tessellation, and where the method cannot win. It is Tesela's own proposal.

A tokenizer with a fixed patch size ([page 05](05_learned-tokenizers.md)) spends the same symbols on a smooth region and on a front. Here each region may be one large patch or smaller ones, each patch stores between zero and four stages of symbols, and every patch records a certified bound for every prefix. The pointwise bound is held by the residual after the prediction, so every candidate description of a field has the same guarantee and they differ only in length. The usual rate-distortion cost $`J = D + \lambda R`$ (distortion $`D`$, rate $`R`$, multiplier $`\lambda`$; [Sullivan and Wiegand 1998](#ref-sullivan)) therefore reduces to the number of coded bits.

![Left: one pruning step comparing the cost of a node as a leaf with the summed cost of its four children. Right: the prefixes of one leaf, with the measured errors, the certified bound that rounds each one up on the bound grid, and the largest bound from each level on, which is what the header takes over all leaves (schematic).](../svg/tessellation.svg)

## 1. Candidate trees

On grids and latitude-longitude grids the candidates are the nodes of a quadtree over the index space. A node of side above 64 is always split, a node of side at most 8 is always a leaf, and the nodes between are decision nodes with one flag each. On meshes and point clouds the candidates are the nodes of a k-d tree that splits at the median of the widest axis: above 1024 points always split, at most 64 points always a leaf. The tree depends on the domain alone, so the decoder rebuilds it and only the flags travel. Nodes are indexed by Morton keys ([Burstedde et al. 2011](#ref-burstedde)).

## 2. Normalization and the grid of bounds

For a node $`n`$ with values $`u_i`$ the encoder takes the quantized mean $`\hat m_n`$, the gain $`g_n`$ and normalized values $`y_i`$:

```math
\hat m_n = 2\varepsilon \operatorname{rint}\left(\frac{\bar u_n}{2\varepsilon}\right), \qquad g_n = \max_{i \in n} \lvert u_i - \hat m_n \rvert, \qquad y_i = \frac{u_i - \hat m_n}{\hat g_n}
```

where $`\bar u_n`$ is the patch mean. Gains and bounds are stored as indices of one logarithmic grid of ratio $`2^{1/8}`$:

```math
B(j) = \varepsilon \, 2^{j/8}, \quad j = 0, \ldots, 255, \qquad \mathrm{idx}(e) = \min \{ j : B(j) \ge e \}
```

The rounded gain is $`\hat g_n = B(\mathrm{idx}(g_n))`$ when $`g_n \gt \varepsilon`$ and 1 otherwise (index zero). A bound index costs one symbol instead of a floating-point number.

## 3. The network and its prefixes

The network receives a patch as a set of points (coordinates mapped to $`[-1, 1]^2`$ and the normalized values), with the patch size entering as $`\kappa_n = (\log_2 \lvert n \rvert - 6)/6`$. The set encoder and decoder are those of the set-field tokenizer: Fourier features ([Tancik et al. 2020](#ref-tancik)) and sine layers ([Sitzmann et al. 2020](#ref-siren)) modulated by the latent ([Perez et al. 2018](#ref-film)). The latent of six numbers is quantized by residual finite scalar quantization with 4 stages of levels $`(8, 8, 8, 5, 5, 5)`$ ([Mentzer et al. 2023](#ref-mentzer), [Lee et al. 2022](#ref-lee)). With $`r`$ stages the prediction is

```math
p^{(0)}_i = \hat m_n, \qquad p^{(r)}_i = \hat m_n + \hat g_n \, \mathrm{dec}\left(\hat z^{(r)}, \kappa_n; x_i\right), \quad r = 1, \ldots, 4
```

A patch stores $`l_n \in \{0, \ldots, 4\}`$ stages and is coded with $`p^{(l_n)}`$; with $`l_n = 0`$ it is predicted by its mean alone. The loss is the sum over $`r`$ of the mean squared error of each prefix, so every prefix is usable.

## 4. The cost of a leaf and the optimal pruning

Node $`n`$ coded as one leaf with $`l`$ stages is priced from static models of each stream:

```math
J_{\mathrm{leaf}}(n, l) = c_{\mathrm{lev}}(l) + c_{\mathrm{mean}}(\Delta_n) + c_{\mathrm{gain}}(j_n) + \sum_{\rho} c_{\mathrm{bnd}}\left(j^{(\rho)}_n\right) + \sum_{t \le l} c_t(\mathrm{digits}) + c_{\mathrm{res}}\left(u - p^{(l)}\right)
```

The terms are the costs of the stage count, of the difference $`\Delta_n`$ of the mean index from the parent's (a proxy for the difference to the previous leaf), of the gain index $`j_n`$, of the bound indices, of the symbol digits and of the residual codes. Each cost is a length under add-one smoothed counts, $`c(a) = -\log_2 \frac{\mathrm{count}(a) + 1}{\mathrm{total} + \lvert A \rvert}`$ with $`A`$ the symbols seen. With $`\chi(n) = 1`$ for a decision node (one flag) and 0 otherwise, the least cost of a subtree is

```math
J^{*}(n) = \chi(n) + \min\left( \min_{l} J_{\mathrm{leaf}}(n, l), \sum_{c \in \mathrm{ch}(n)} J^{*}(c) \right)
```

with an infinite leaf cost where a node must be split and an infinite split cost where it cannot be. A tie keeps the leaf. **Optimality:** for fixed models, $`J^{*}`$ at the root is the least total of leaf costs and flags over all tilings and stage counts (by induction from the leaves, since a tiling of a subtree either is the node or splits it, and costs add). This is pruning under an additive rate cost ([Chou et al. 1989](#ref-chou)).

The models depend on the tiling, so the encoder runs two passes: the first counts every candidate at every stage count, the second counts the streams of the first tiling. Alternating choice and model re-estimation is the idea of entropy-constrained quantization ([Chou et al. 1989b](#ref-chou-ecvq)). The residual may be coded as codes or as their differences, so each tree is pruned with both prices. The pruning follows the estimate, not the coded size: each real stream has its own table, and the estimate prices the residual under one table while the coder may use several.

## 5. The guard over fixed tilings

To close that gap the encoder also codes the field with every fixed tree of the patch range $`\mathcal{S}`$ (8, 16, 32, 64 on grids; 64 to 1024 points on meshes) and returns the shortest. With $`\lvert d \rvert`$ the payload bits of a description $`d`$, $`d_{\mathrm{ad}}`$ the adaptive one and $`d_s`$ the fixed one of size $`s`$:

```math
\lvert d^{\star} \rvert = \min\left( \lvert d_{\mathrm{ad}} \rvert, \min_{s \in \mathcal{S}} \lvert d_s \rvert \right)
```

so the result is never longer than a fixed tree of the range. This holds field by field, with no assumption about the estimate. It compares only with uniform tilings of the same network, says nothing about a different network and nothing about error (all candidates meet the bound). Where a uniform tiling was kept, adaptivity gained nothing on that field.

## 6. Certified prefix bounds

For a patch with $`l_n`$ stages and each prefix $`\rho = 1, \ldots, l_n`$ (only $`\rho = 0`$ when $`l_n = 0`$), the encoder measures the error of the very prediction the decoder will rebuild and stores

```math
j^{(\rho)}_n = \mathrm{idx}\left( \max_{i \in n} \lvert u_i - p^{(\rho)}_i \rvert + \delta_{\mathrm{pre}} \right), \qquad \delta_{\mathrm{pre}} = 10^{-6} \left( \max_i u_i - \min_i u_i \right)
```

**Validity.** If a decoder's prefix prediction $`\tilde p`$ differs from the encoder's by at most $`\delta_{\mathrm{pre}}`$ everywhere, then by the triangle inequality every value is within $`B(j^{(\rho)}_n)`$ of the source. The certified bound of a patch at a prefix level is the stored bound of the stages read; it can rise from one level to the next where a later stage has the larger error. The header gives one bound for the whole field at each level, the largest over the patches followed by a maximum over the finer levels, so that it never increases. **Tightness.** With $`E`$ the leaf error, if $`E + \delta_{\mathrm{pre}} \gt \varepsilon`$ then $`B(\mathrm{idx}(E + \delta_{\mathrm{pre}})) \lt 2^{1/8}(E + \delta_{\mathrm{pre}})`$; otherwise the bound is $`\varepsilon`$. A patch whose error is far below $`\varepsilon`$ keeps the bound $`\varepsilon`$, and the bound of the header can be far above the error of most patches, since the worst one sets it. A prefix is a prediction without residual; the field within $`\varepsilon`$ needs all streams. Controlled partial reading exists for other compressors ([Liang et al. 2021](#ref-liang), [Magri and Lindstrom 2023](#ref-magri), [Yang et al. 2025](#ref-yang)); there the statement concerns the field as a whole, here it is stored per leaf for learned symbols.

## 7. Streams, encoder and decoder

The streams are `tree`, `levels`, `means`, `gains`, `bounds`, the four symbol streams, `residual` and `escapes`. The residual takes one table or the class tree of [page 02](02_prediction-and-entropy-coding.md), over codes or differences; the plain form is always a candidate. The decoder reads the tree, rebuilds each leaf's prediction from means, gains and symbols, and adds the residual.

**Parameters.** Encoder width 128, decoder width 64, 4 stages, patches 8 to 64, leaves 64 to 1024 points, two passes, guard on, adaptive residual. Four switches (fixed tree, fixed stage count, no bound stream, no guard) are used for ablation. **Cost.** Per tree a set encoder pass over $`N D_t`$ points and a decoder pass over $`4 N D_t`$ points, with $`D_t`$ candidate depths (4 on a grid, 5 on a mesh); the guard multiplies the network work by five on a grid and six on a mesh. The decoder is unaffected. **Engine:** `teselado.learned.tessellation.TessellationCodec` (id `tessellation`), with `teselado.tessellate`.

## 8. Certified recovery over the tessellation

The [certified recovery](07_certified-conservative-recovery.md) takes the tessellation as its base. The base codes the field at $`\varepsilon_q`$; its prediction $`p_T`$ and residual grid are split off, and offsets are chosen on $`u - p_T`$:

```math
\hat u_i = p_{T,i} + \left( 2\varepsilon_q q_i + o_{j_k} \right), \qquad i \in R_k
```

The tree and symbols are made without knowledge of the offsets; only the residual codes are recomputed. A full decode satisfies both guarantees on a platform whose prediction differs by at most $`\delta`$, and the encoder verifies both. A prefix decode carries the pointwise bounds only and no statement about integrals. The guard's property concerns the base description, not the final payload after the offsets, and the tree was not chosen with the offsets in mind. Nothing extra is trained. **Engine:** `teselado.learned.tessellation.TeselaCodec` (id `tesela`).

## 9. Where the method cannot win

- **Where symbols do not pay.** If the patch prediction leaves no less to code than the symbols cost, the pruning picks zero stages, and the field is described by patch means and a residual, with one prefix.
- **Where the estimate misleads.** The pruning is exact for its estimate; the guard repairs the gap only against fixed trees.
- **Oblique structure.** Quadtree and median-split tiles cannot follow an oblique front.
- **Encoding cost.** The guard multiplies the network work.
- **Trained state.** The statements hold for any trained weights, but they say nothing about whether the learned part is useful on a field; that is measured, and recorded in `data/derived/matrix.json` and on the Benchmark page of the site.

## References

- <a id="ref-burstedde"></a>C. Burstedde, L. C. Wilcox, O. Ghattas. p4est: scalable algorithms for parallel adaptive mesh refinement on forests of octrees. SIAM Journal on Scientific Computing, 2011. [doi:10.1137/100791634](https://doi.org/10.1137/100791634)
- <a id="ref-chou"></a>P. A. Chou, T. Lookabaugh, R. M. Gray. Optimal pruning with applications to tree-structured source coding and modeling. IEEE Transactions on Information Theory, 1989. [doi:10.1109/18.32124](https://doi.org/10.1109/18.32124)
- <a id="ref-chou-ecvq"></a>P. A. Chou, T. Lookabaugh, R. M. Gray. Entropy-constrained vector quantization. IEEE Transactions on Acoustics, Speech, and Signal Processing, 1989. [doi:10.1109/29.17498](https://doi.org/10.1109/29.17498)
- <a id="ref-film"></a>E. Perez, F. Strub, H. de Vries et al. FiLM: visual reasoning with a general conditioning layer. AAAI, 2018. [arXiv:1709.07871](https://arxiv.org/abs/1709.07871)
- <a id="ref-lee"></a>D. Lee, C. Kim, S. Kim et al. Autoregressive image generation using residual quantization. CVPR, 2022. [arXiv:2203.01941](https://arxiv.org/abs/2203.01941)
- <a id="ref-liang"></a>X. Liang, Q. Gong, J. Chen et al. Error-controlled, progressive, and adaptable retrieval of scientific data with multilevel decomposition. SC, 2021. [doi:10.1145/3458817.3476179](https://doi.org/10.1145/3458817.3476179)
- <a id="ref-magri"></a>V. A. P. Magri, P. Lindstrom. A general framework for progressive data compression and retrieval. IEEE Transactions on Visualization and Computer Graphics, 2023. [doi:10.1109/TVCG.2023.3327186](https://doi.org/10.1109/TVCG.2023.3327186)
- <a id="ref-mentzer"></a>F. Mentzer, D. Minnen, E. Agustsson et al. Finite scalar quantization: VQ-VAE made simple. 2023. [arXiv:2309.15505](https://arxiv.org/abs/2309.15505)
- <a id="ref-siren"></a>V. Sitzmann, J. N. P. Martel, A. W. Bergman et al. Implicit neural representations with periodic activation functions. 2020. [arXiv:2006.09661](https://arxiv.org/abs/2006.09661)
- <a id="ref-sullivan"></a>G. J. Sullivan, T. Wiegand. Rate-distortion optimization for video compression. IEEE Signal Processing Magazine, 1998. [doi:10.1109/79.733497](https://doi.org/10.1109/79.733497)
- <a id="ref-tancik"></a>M. Tancik, P. P. Srinivasan, B. Mildenhall et al. Fourier features let networks learn high frequency functions in low dimensional domains. 2020. [arXiv:2006.10739](https://arxiv.org/abs/2006.10739)
- <a id="ref-yang"></a>Z. Yang, S. Di, L. Zhang et al. IPComp: interpolation based progressive lossy compression for scientific applications. HPDC, 2025. [doi:10.1145/3731545.3731578](https://doi.org/10.1145/3731545.3731578)
