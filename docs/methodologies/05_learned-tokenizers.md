# 05. Learned tokenizers

How is a network used to describe a field, and why does the pointwise bound still hold whatever the network returns? This page covers the convolutional VQ-VAE, finite scalar quantization (FSQ), residual FSQ, an autoencoder used as a predictor, and the set-field tokenizer.

A tokenizer turns a field into a short list of integers, and a decoder rebuilds a prediction from them. Every learned coder here has the same frame. A network fitted on training fields produces the symbols and the prediction $`p`$, and then the error-bounded residual brings the prediction within $`\varepsilon`$:

```math
q_i = \operatorname{rint}\left(\frac{u_i - p_i}{2\varepsilon}\right), \qquad \hat u_i = p_i + 2\varepsilon q_i, \qquad \lvert u_i - \hat u_i \rvert \le \varepsilon
```

The bound follows from the rounding, not from the network. A network that is wrong costs bits in the residual codes and never costs accuracy. This division is needed because a network that acts alone gives no pointwise bound; published work reports that an autoencoder at a high compression ratio can leave a maximum pointwise error far above its mean error ([Liu et al. 2021](#ref-liu), [Huang and Hoefler 2022](#ref-huang)). Any value still outside $`\varepsilon`$ after the cast to the source type is escaped.

![A patch passes an encoder, becomes a code, a decoder rebuilds a prediction, and the residual quantizer brings the result within eps (schematic).](../svg/learned-tokenizer.svg)

All the learned methods run on two-dimensional data: volumes are not measured. The network weights (and a codebook, if any) are shared decoder state: each description records the SHA-256 of their canonical bytes, the decoder checks it, and their size is reported apart from the payload. Every class is a subclass of `teselado.learned.base.LearnedCodec`.

## 1. Convolutional VQ-VAE tokenizer

**Idea.** The discrete autoencoder of [van den Oord et al. 2017](#ref-oord): an encoder gives a grid of latent vectors, each is replaced by the closest entry of a learned codebook, and a decoder reconstructs the input. The field is scaled to $`[-1, 1]`$ by the training range, $`x = 2(u - \mathrm{lo})/(\mathrm{hi} - \mathrm{lo}) - 1`$. The encoder downsamples by $`f = 8`$ to 32 latent channels, so a field of $`H \times W`$ values gives $`\lceil H/8 \rceil \times \lceil W/8 \rceil`$ symbols. The codebook holds $`K = 512`$ vectors $`e_k`$ of dimension 32:

```math
k_j = \operatorname{arg\,min}_{k} \lVert z_j - e_k \rVert_2, \qquad \tilde z_j = e_{k_j}
```

$`z_j`$ is the latent vector at position $`j`$, $`k_j`$ the symbol written. The assignment has no useful gradient, so the backward pass copies the gradient at $`\tilde z_j`$ to $`z_j`$ (straight-through). The loss is

```math
\mathcal{L} = \frac{1}{\lvert x \rvert} \sum_i (\hat x_i - x_i)^2 + \beta_c \, \frac{1}{\lvert z \rvert} \sum_j \lVert z_j - \operatorname{sg}(\tilde z_j) \rVert_2^2, \qquad \beta_c = 0.25
```

where $`\hat x`$ is the network output and $`\operatorname{sg}`$ stops the gradient. The codebook is updated by exponential moving averages, as in the hierarchical model of [Razavi et al. 2019](#ref-razavi):

```math
N_k' = \gamma_e N_k + (1 - \gamma_e) n_k, \quad m_k' = \gamma_e m_k + (1 - \gamma_e) \sum_{j : k_j = k} z_j, \quad e_k' = \frac{m_k' + \eta e_k}{N_k' + \eta}
```

Primes mark the values after the batch, $`n_k`$ counts the batch latents assigned to code $`k`$, $`\gamma_e = 0.99`$ and $`\eta = 10^{-5}`$ keeps an unused code where it is. Vector quantizers tend to use only part of their codebook ([Łańcucki et al. 2020](#ref-lancucki), [Yu et al. 2022](#ref-yu)). Two remedies are applied: a k-means initialisation on the first batch ([Zeghidour et al. 2021](#ref-zeghidour)), and replacement of any code with $`N_k`$ below $`2 \bar N / K`$ (with $`\bar N`$ the mean count) by a latent of the current batch.

**Streams:** the symbols under a static table, and the residual. **Cost:** one encoder and one decoder pass. **Where it fails:** the symbols are chosen without knowledge of $`\varepsilon`$, so the split between symbol bits and residual bits is set by training and not by the bound; one model serves every bound; no prefix of the single stream decodes; no integral is kept. **Engine:** `teselado.learned.tokenizer.VqVaeCodec` (id `vqvae`), with the quantizer of the [vector-quantize-pytorch](../frameworks/03_vector-quantize-pytorch/vector-quantize-pytorch.md) package.

## 2. Finite scalar quantization

**Idea.** FSQ ([Mentzer et al. 2023](#ref-mentzer)) removes the codebook. Each latent channel is bounded and rounded to a few levels, and the code set is the product of the levels. The levels are $`L = (8, 5, 5, 5)`$, giving 1000 codes. For channel $`j`$:

```math
b_j = \tanh(z_j + s_j) \, \ell_j - o_j, \qquad \tilde z_j = \frac{\operatorname{rint}(b_j)}{\lfloor L_j / 2 \rfloor}
```

with $`\ell_j = (L_j - 1)(1 + 10^{-3})/2`$, an offset $`o_j = 1/2`$ for even $`L_j`$ and 0 otherwise, and $`s_j = \operatorname{atanh}(o_j / \ell_j)`$. The symbol of a position is the mixed-radix number of the digits $`d_j`$ of its channels:

```math
s = \sum_{j=1}^{4} d_j \prod_{k \lt j} L_k, \qquad 0 \le s \lt \prod_j L_j = 1000
```

The tanh keeps every channel in range whatever the encoder produces, so no code can become unreachable and no auxiliary loss is needed. The loss is the mean squared error alone. The convolutional shell is that of section 1, with four latent channels. The capacity is $`\log_2 1000 \approx 9.97`$ bits against 9 bits for 512 codes, so the two are not compared at equal symbol capacity; the payload of each is measured. **Parameters:** downsampling 8, width 64, the four levels; none searched on validation data. **Limits:** as section 1. **Engine:** `teselado.learned.tokenizer.FsqCodec` (id `fsq`).

## 3. Residual FSQ

**Idea.** A second quantizer codes what the first left, a third what the second left, and a decoder can stop after any stage ([Zeghidour et al. 2021](#ref-zeghidour), [Lee et al. 2022](#ref-lee)). The engine uses four stages of levels $`(8, 5, 5, 5)`$. The input is softly bounded, $`r^{(0)} = c \tanh(z / c)`$ with $`c = 1 + 1/(L - 1)`$ per channel, and stage $`q = 0, \ldots, 3`$ works at scale $`\sigma_q = L^{-q}`$:

```math
\tilde z^{(q)} = \sigma_q \, Q\left(\frac{r^{(q)}}{\sigma_q}\right), \qquad r^{(q+1)} = r^{(q)} - \tilde z^{(q)}
```

```math
Q(a)_j = \frac{2}{L_j - 1} \left\lfloor \frac{(L_j - 1)(\operatorname{clamp}(a_j, -1, 1) + 1)}{2} + \frac12 \right\rfloor - 1
```

The decoded latent of the first $`n_q`$ stages is their sum. If every training step used all stages, shorter prefixes would be meaningless, so the number of stages is drawn uniformly from 1 to 4 per training batch (quantizer dropout).

**Prefixes and bounds.** The streams `symbols.q0` to `symbols.q3` are separate, so a decoder can rebuild the prediction $`p^{(n)}`$ from the first $`n`$ only. The header records for every prefix a measured bound, made non-increasing by a suffix maximum and rounded up on a geometric grid:

```math
B_n = \varepsilon \, 2^{k_n / 8}, \qquad k_n = \min\left\{ k : \varepsilon \, 2^{k/8} \ge \max_{m \ge n} \lVert u - p^{(m)} \rVert_{\infty} \right\}
```

These bounds are measured by the encoder on its own decode and carry no margin for a different machine. The full decode, with the residual, meets $`\varepsilon`$. **Where it fails:** a coarse prefix may be far off at a few points even when its average error is small, and nothing in training targets the maximum. **Engine:** `teselado.learned.tokenizer.ResidualFsqCodec` (id `rfsq`).

## 4. Autoencoder as a predictor

**Idea.** The network sits inside a predictive coder, as in AE-SZ ([Liu et al. 2021](#ref-liu)). The field is cut into blocks of $`32 \times 32`$ values; an autoencoder maps a block to 16 latent numbers, quantized with step $`\Delta_z = 0.05`$. Each block is coded either by Lorenzo restricted to the block ([page 02](02_prediction-and-entropy-coding.md)) or by the autoencoder prediction with a dual-quantized residual. The autoencoder is kept for a block when

```math
H(q_b) + 16 \, \bar h_z \lt H(\Delta c_b)
```

$`H`$ is the empirical zeroth-order entropy of a block's codes in bits, $`q_b`$ the residual codes, $`\Delta c_b`$ the Lorenzo differences and $`\bar h_z`$ the entropy per latent number over the whole field. It is a local estimate; it decides which predictor is used, not whether the bound holds. The decoded block is

```math
\hat u = \begin{cases} p + 2\varepsilon q & \text{autoencoder block} \\ 2\varepsilon \, \operatorname{cumsum}(\Delta c) & \text{Lorenzo block} \end{cases}
```

The training loss is the reconstruction error plus $`\lambda_z = 2 \times 10^{-4}`$ times the mean magnitude of the latents in units of $`\Delta_z`$, a proxy for their rate (a learned prior would estimate it, [Ballé et al. 2018](#ref-balle)). **Streams:** `select` (a flag per block), `symbols`, `residual`. **Where it fails:** Lorenzo blocks are cut off from their neighbours. **Engine:** `teselado.learned.aepredictor.AePredictorCodec` (id `ae-predictor`).

## 5. Set-field tokenizer

**Idea.** This coder does not see an image. It sees, per patch, a set of points with coordinates and values, and returns a value at any coordinate, so it runs on grids, latitude-longitude grids, meshes and point clouds. Representing a field as a network of coordinates is the principle of neural-field compression ([Dupont et al. 2021](#ref-coin)); here the decoder is shared by all patches and only the code of a patch is sent. Grids are cut into $`p \times p`$ blocks and meshes into k-d leaves of at most $`\ell`$ points. The patch mean is quantized apart (bin width $`2\varepsilon`$), and the network models the deviation from the decoded mean, divided by one scale $`s`$, the root mean square of those deviations over the training fields. The coordinate $`c`$ enters through 16 Gaussian Fourier features ([Tancik et al. 2020](#ref-tancik)):

```math
\phi(c) = \left[ \sin(2\pi B c), \cos(2\pi B c) \right] \in \mathbb{R}^{32}
```

with $`B`$ a fixed random matrix of standard deviation 3. A multilayer perceptron encodes each point; the point outputs of a patch are averaged (so the code does not depend on point order or count) and projected to six numbers, quantized by FSQ with levels $`(8, 8, 8, 5, 5, 5)`$ (64,000 codes, at most 16 bits per patch). The decoder is a sinusoidal network ([Sitzmann et al. 2020](#ref-siren)) whose layers are modulated by the code ([Perez et al. 2018](#ref-film)):

```math
h^{(l+1)} = \sin\left( \omega_0 \left( (W_l h^{(l)} + a_l) \odot (1 + \gamma_l(\tilde z_p)) + \delta_l(\tilde z_p) \right) \right), \qquad \omega_0 = 30
```

$`h^{(l)}`$ is the hidden vector of layer $`l`$, $`\gamma_l`$ and $`\delta_l`$ come from a linear map of the code $`\tilde z_p`$. The prediction of point $`i`$ of patch $`p`$ is $`\hat m_p + s y_i`$, with $`y_i`$ the decoder output. **Streams:** `symbols`, `side` (mean differences), residual, escapes. **Parameters:** patch 16 and leaf 256 by default; the product trains patch sizes 8, 16 and 32 (grids) and leaves 64, 256 and 1024 (meshes) and chooses among them on validation fields at each bound. No smaller patch is trained, so where 8 is chosen a smaller one could do better. **Where it fails:** every patch has the same size and one symbol whether the field is flat or detailed there, and the tiling does not depend on $`\varepsilon`$. The [tessellation](08_bound-targeted-tessellation.md) removes both restrictions. **Engine:** `teselado.learned.setfield.SetFieldCodec` (id `set-field`).

## 6. Double precision and what it settles

The residual is computed against the prediction on the machine that encodes. Another processor rounds a network differently. When the half of the network that turns symbols into predictions ran in single precision, descriptions decoded under an older instruction set moved enough to leave the bound. The symbols are therefore chosen in single precision, and that half runs in double precision, in the encoder as in the decoder, on the processor, with deterministic algorithms and one thread (`decoder_precision="double"` is the default). The same descriptions then stayed within their bound, on the older instruction set and on a graphics card.

This settles that no measured description left its bound in those comparisons. It does not settle bit exactness: predictions differ by rounding, and a value stored in single precision can change when its prediction lies at the boundary between two such numbers. The codecs are not declared bit-exact, because equality is measured and not proven.

## References

- <a id="ref-balle"></a>J. Ballé, D. Minnen, S. Singh et al. Variational image compression with a scale hyperprior. ICLR, 2018. [arXiv:1802.01436](https://arxiv.org/abs/1802.01436)
- <a id="ref-coin"></a>E. Dupont, A. Goliński, M. Alizadeh et al. COIN: compression with implicit neural representations. 2021. [arXiv:2103.03123](https://arxiv.org/abs/2103.03123)
- <a id="ref-film"></a>E. Perez, F. Strub, H. de Vries et al. FiLM: visual reasoning with a general conditioning layer. AAAI, 2018. [arXiv:1709.07871](https://arxiv.org/abs/1709.07871)
- <a id="ref-huang"></a>L. Huang, T. Hoefler. Compressing multidimensional weather and climate data into neural networks. 2022. [arXiv:2210.12538](https://arxiv.org/abs/2210.12538)
- <a id="ref-lancucki"></a>A. Łańcucki, J. Chorowski, G. Sanchez et al. Robust training of vector quantized bottleneck models. IJCNN, 2020. [doi:10.1109/IJCNN48605.2020.9207145](https://doi.org/10.1109/IJCNN48605.2020.9207145)
- <a id="ref-lee"></a>D. Lee, C. Kim, S. Kim et al. Autoregressive image generation using residual quantization. CVPR, 2022. [arXiv:2203.01941](https://arxiv.org/abs/2203.01941)
- <a id="ref-liu"></a>J. Liu, S. Di, K. Zhao et al. Exploring autoencoder-based error-bounded compression for scientific data. 2021. [arXiv:2105.11730](https://arxiv.org/abs/2105.11730)
- <a id="ref-mentzer"></a>F. Mentzer, D. Minnen, E. Agustsson et al. Finite scalar quantization: VQ-VAE made simple. 2023. [arXiv:2309.15505](https://arxiv.org/abs/2309.15505)
- <a id="ref-oord"></a>A. van den Oord, O. Vinyals, K. Kavukcuoglu. Neural discrete representation learning. 2017. [arXiv:1711.00937](https://arxiv.org/abs/1711.00937)
- <a id="ref-razavi"></a>A. Razavi, A. van den Oord, O. Vinyals. Generating diverse high-fidelity images with VQ-VAE-2. 2019. [arXiv:1906.00446](https://arxiv.org/abs/1906.00446)
- <a id="ref-siren"></a>V. Sitzmann, J. N. P. Martel, A. W. Bergman et al. Implicit neural representations with periodic activation functions. 2020. [arXiv:2006.09661](https://arxiv.org/abs/2006.09661)
- <a id="ref-tancik"></a>M. Tancik, P. P. Srinivasan, B. Mildenhall et al. Fourier features let networks learn high frequency functions in low dimensional domains. 2020. [arXiv:2006.10739](https://arxiv.org/abs/2006.10739)
- <a id="ref-yu"></a>J. Yu, X. Li, J. Y. Koh et al. Vector-quantized image modeling with improved VQGAN. ICLR, 2022. [arXiv:2110.04627](https://arxiv.org/abs/2110.04627)
- <a id="ref-zeghidour"></a>N. Zeghidour, A. Luebs, A. Omran et al. SoundStream: an end-to-end neural audio codec. 2021. [arXiv:2107.03312](https://arxiv.org/abs/2107.03312)
