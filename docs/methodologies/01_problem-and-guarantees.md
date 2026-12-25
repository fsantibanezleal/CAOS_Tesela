# 01. The problem and the guarantees

What is described, what does a description cost, and which promises does it keep? This page defines the field, the description and the two guarantees that every other page of this folder refers to.

## 1. Field, domain and weights

A simulation, a reanalysis or a measurement produces a physical field: one number at each point of a domain. Storage and network capacity force many owners of such data to keep a reduced copy. The European Centre for Medium-Range Weather Forecasts reports that its archive grows by roughly 480 terabytes each day ([ECMWF 2026](#ref-ecmwf)), and a survey of nine application domains states that simulations and instruments produce volumes beyond the capacity of networks, storage and analysis ([Cappello et al. 2025](#ref-cappello)).

Tesela treats one scalar field at a time. A domain $`\Omega`$ is sampled at $`N`$ points $`x_i`$, and each point carries a quadrature weight $`w_i \gt 0`$ (a cell area, a cell volume or a nodal area). The field is the list of its values:

```math
u = (u_1, \ldots, u_N) \in \mathbb{R}^N, \qquad u_i = u(x_i), \qquad \int_\Omega u \approx \sum_{i=1}^{N} w_i u_i
```

The last relation is the quadrature rule that gives the integral of the field. It is the only place where the weights enter the guarantees. Four kinds of domain occur.

| Domain | Weight $`w_i`$ | Engine constructor |
|---|---|---|
| Regular grid (1 to 3 dimensions) | product of the grid spacings | `teselado.domain.Domain.grid` |
| Latitude-longitude grid | cosine of the latitude times the two angular steps in radians | `teselado.domain.Domain.latlon` |
| Triangle mesh in the plane | one third of the area of every triangle at the node | `teselado.domain.Domain.mesh2d` |
| Point cloud | given weights, or 1 over $`N`$ | `teselado.domain.Domain.pointcloud` |

The weights come from `Domain.weights()`. On the latitude-longitude grid a cell near a pole covers less area than a cell at the equator, so its value counts for less in an integral. A worked case: with angular steps of 5.625 degrees in both directions, the weight of a cell at latitude 0 is the square of that step in radians, about 0.00964 (in units of solid angle), and at latitude 60 degrees it is half of that. The vector fields of a source would be described component by component.

## 2. Description, size and rate

An encoder maps the field to a description $`\mathfrak{D}`$, a byte string. A decoder maps $`\mathfrak{D}`$ and the domain back to a field $`\hat u`$. The description holds some structure (patches or regions), a sequence of integers, side information such as patch means, and, for some methods, the indices that restore the integrals. Its size $`\lvert\mathfrak{D}\rvert`$ is the number of bits of all its streams, and the rate is the number of bits per value:

```math
\mathcal{R} = \frac{\lvert\mathfrak{D}\rvert}{N}, \qquad \mathrm{CR} = \frac{\beta}{\mathcal{R}}
```

Here $`\beta`$ is the number of bits of one value in the source type and $`\mathrm{CR}`$ is the compression ratio. For a source stored in single precision, $`\beta = 32`$, and a description of 2 bits per value has a ratio of 16.

What counts is fixed, so that two methods can be compared.

- Every stream of the description, side information included, is counted.
- The header is not counted: the codec name, the parameters, the hash of the domain, the bound and a few numbers of each field, among them its least and greatest value, which the decoder needs. Its size is reported apart, in bytes and in bits per value.
- State fitted on training fields, such as a basis, a codebook or network weights, is shared by encoder and decoder, as the code of a compressor is shared. Its size is reported separately.

A rate is only compared between descriptions that meet the same guarantees on the same field. The measured rates are in `data/derived/matrix.json` and on the Benchmark page of the site.

## 3. The pointwise bound

The user chooses an absolute bound $`\varepsilon \gt 0`$ in the unit of the field. The decoded field must satisfy

```math
\max_{1 \le i \le N} \lvert u_i - \hat u_i \rvert \le \varepsilon
```

This is a statement about every value of one field, not about an average. It must hold in the floating-point arithmetic of the decoder, including the cast back to the source type.

The experiments choose the bound as a fraction of the value range of the training data of a case:

```math
\varepsilon = \varepsilon_{\mathrm{rel}} \, \mathrm{span}, \qquad \varepsilon_{\mathrm{rel}} \in \{10^{-2}, 10^{-3}, 10^{-4}\}
```

Here $`\mathrm{span}`$ is the largest training value minus the smallest one. The bound is therefore the same for every held-out field and is never fitted to the field being coded. A held-out field may hold values outside the training range; the bound still applies to them. For a field whose training range is 200 K, the middle fraction gives a bound of 0.2 K.

A method cannot always meet the bound from its prediction alone. It then spends further bits on the values that miss it, and those bits are part of its size. In the engine, the base class `teselado.codecs.base.Codec.encode` decodes its own streams, finds every value outside $`\varepsilon`$ (`teselado.quantize.verify_bound`) and stores it exactly in an `escapes` stream.

## 4. Regional integrals and their tolerance

The domain is split into regions $`R_1, \ldots, R_{N_R}`$ that do not overlap and cover all points. On grids and on the sphere grid a region is a block of 16 values along each axis. On meshes and point clouds it is a leaf of a k-d tree of the points that holds at most 256 of them. The decoder rebuilds the partition from the domain, so it costs no bits (`teselado.certify.regions_for`). The integral of region $`k`$ and its weight are

```math
M_k(u) = \sum_{i \in R_k} w_i u_i, \qquad W_k = \sum_{i \in R_k} w_i
```

The conserving methods add a second requirement:

```math
\left\lvert M_k(\hat u) - M_k(u) \right\rvert \le \tau \quad \text{for every } k, \qquad \tau = 0.01 \, \varepsilon \, W
```

$`W`$ is the weight of a full region. On a regular grid it is the cell area or volume times the number of values of a block. On the sphere grid and on meshes it is the weight of the heaviest region, because the certified recovery needs $`\tau`$ to exceed the decoder tolerance times the weight of every region (a mesh that grows coarse toward its far field would break this if $`\tau`$ were scaled by the mean weight). The pipeline builds the two numbers in `data-pipeline/pipeline/bounds.py`, and the engine measures them with `teselado.metrics.region_integrals` and `teselado.metrics.integral_error_over_tau`.

The pointwise bound alone does not give this. A region of weight $`W_k`$ whose values are each within $`\varepsilon`$ may have an integral wrong by as much as $`\varepsilon W_k`$, since errors of one sign add:

```math
\left\lvert M_k(\hat u) - M_k(u) \right\rvert \le \sum_{i \in R_k} w_i \lvert \hat u_i - u_i \rvert \le \varepsilon \, W_k
```

A worked case on a two-dimensional grid with unit spacing: a block holds 256 values, so $`W_k = 256`$. With $`\varepsilon = 10^{-3}`$ the pointwise bound allows an error of 0.256 in the region sum, while the tolerance is 0.00256, a hundredth of it. In the same case the tolerance corresponds to an average shift of $`10^{-5}`$ per value. The two requirements are independent: neither implies the other at this tolerance.

![Two panels. Left: eight values, each with a band of plus or minus eps and a decoded dot inside the band. Right: eight weighted errors of both signs whose sum stays within tau (schematic).](../svg/guarantees.svg)

## 5. Certified prefixes

A third property concerns a reader who stops early. The streams of some descriptions are ordered so that a prefix $`\mathfrak{D}^{(q)}`$ already decodes to a field $`\hat u^{(q)}`$ over the whole domain. A certificate is a value $`B^{(q)}_i`$ for every point, computable from the prefix alone, with

```math
\lvert u_i - \hat u^{(q)}_i \rvert \le B^{(q)}_i \quad \text{for every } i
```

A prefix carries no residual correction, so its error can be much larger than $`\varepsilon`$. The certificate states how large, on the decoder's own result. A certificate is useful when no point exceeds it and when it is close to the measured error. It concerns the pointwise error only; regional integrals are certified by the full description. A method without an ordered description makes no prefix statement. The engine reads prefixes with `Codec.decode_prefix`, which refuses a codec that has none.

## 6. What a consumer needs each guarantee for

| Guarantee | What it lets a consumer do | Why an average error is not enough |
|---|---|---|
| Pointwise bound | Read any single value, a local maximum or a threshold crossing with a known margin | A small root mean square error says nothing about the worst value |
| Regional integrals | Add mass, energy or water over a block or a mesh leaf and trust the total | A worst value says nothing about totals; errors of one sign accumulate |
| Certified prefix | Read a coarse preview and know how far it may be from the field | A truncated description otherwise gives no promise |

A study of the output of a large climate ensemble concluded that lossy compression can be acceptable when its effects are not distinguishable from the natural variability of the system ([Baker et al. 2016](#ref-baker)). For a quantity derived from a field, a bound on the raw data has been reported to fail where error control on the derived quantity succeeded ([Gong et al. 2022](#ref-gong)). The published ways of keeping a regional quantity are described on [page 06](06_keeping-regional-integrals.md).

## 7. What Tesela is and what it is not

Tesela measures error-bounded descriptions of physical fields. It runs a set of published methods and its own proposals on the same held-out fields, at the same three bounds, and records what each description costs and what it keeps. Its own methods are the [certified conservative recovery](07_certified-conservative-recovery.md) and the [bound-targeted tessellation](08_bound-targeted-tessellation.md). The engine is the Python package [`teselado`](../frameworks/01_teselado/teselado.md), and the ten fields are listed on the [cases page](../cases.md).

Error bounds of this kind are old and widely used: SZ-type compressors, ZFP and SPERR all promise a pointwise error ([Tao et al. 2017](#ref-tao)). Tesela is not a replacement for them. The following are outside its problem.

- **Forecasting.** A description is not used to predict the next state of a field, and downstream models are out of scope.
- **Learned tokenizers for volumes.** The volumes are coded by established codecs with the recovery layer over them.
- **Solenoidal or other vector constraints.** A vector field is described component by component, each component keeping its own integrals.
- **Lossless compression.** It appears only as a reference for the rate scale.
- **Other derived quantities.** A region integral is the only derived quantity kept within a tolerance. Gradients, spectra and level sets are not guaranteed, although some are measured (see [page 09](09_measures-and-statistics.md)).
- **Joint coding of time steps.** Each held-out field is described on its own, so it can be read and checked without any other.

The guarantees hold for the decoder platforms on which they are measured (the CPU reference, the CUDA decoder and the browser), within a declared tolerance $`\delta = \min(10^{-6}\,\mathrm{span},\, 10^{-3}\varepsilon)`$. The methods assume no smoothness and no error distribution. They assume finite values, positive weights and a partition known to both sides.

## References

- <a id="ref-baker"></a>A. H. Baker, D. M. Hammerling, S. A. Mickelson et al. Evaluating lossy data compression on climate simulation data within a large ensemble. Geoscientific Model Development, 2016. [doi:10.5194/gmd-9-4381-2016](https://doi.org/10.5194/gmd-9-4381-2016)
- <a id="ref-cappello"></a>F. Cappello, A. Baker, E. Bozdağ et al. Lossy compression of scientific data: applications constrains and requirements. arXiv, 2025. [arXiv:2503.20031](https://arxiv.org/abs/2503.20031)
- <a id="ref-ecmwf"></a>European Centre for Medium-Range Weather Forecasts. The Living Archive: Inside ECMWF's Exabyte-Scale Meteorological Data Repository. 2026. [ecmwf.int/node/31124](https://www.ecmwf.int/node/31124)
- <a id="ref-gong"></a>Q. Gong, X. Liang, B. Whitney et al. Maintaining trust in reduction: preserving the accuracy of quantities of interest for lossy compression. Communications in Computer and Information Science, 2022. [doi:10.1007/978-3-030-96498-6_2](https://doi.org/10.1007/978-3-030-96498-6_2)
- <a id="ref-tao"></a>D. Tao, S. Di, Z. Chen et al. Significantly improving lossy compression for scientific data sets based on multidimensional prediction and error-controlled quantization. IPDPS, 2017. [arXiv:1706.03791](https://arxiv.org/abs/1706.03791)
