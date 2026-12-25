# Software design document: Tesela

Tesela turns a physical field into a short discrete description and recovers the field from it with guarantees the
user can rely on: a pointwise error bound they choose and the integrals of every channel over every patch of the domain,
on grids, latitude-longitude spheres and unstructured meshes. This document is written after the research and the plan
and before any product code (ADR-0075); the guard `scripts/check_sdd.py` holds every requirement to a gate that exists.
The methods live in the engine package `teselado` (repository CAOS_Teselado, published on PyPI); this repository holds
the pipeline, the cases, the benchmark, the web companion, the notebooks, the documentation and the manuscripts.

## Problem and non-goals

Problem: a field u sampled at N points x_i of a domain, with quadrature weights w_i (cell areas or volumes), is turned
into a description D: a tessellation of the domain into patches, a short sequence of discrete symbols per patch and side
information; the field is recovered as u_hat = R(D). The description is useful only if four properties hold together:

1. Rate: the bits per value of every stream of the description, side information included. The header is not counted: it
   holds the parameters of the codec and a few numbers of each field, among them its least and greatest value, and its size is
   given apart, in bytes and in bits per value.
2. Fidelity: relative L2 error, PSNR on the value range and the radially averaged power spectrum of u_hat.
3. Guarantee: |u_i - u_hat_i| <= eps for every value, for a bound eps the user chooses, on every decoder platform that
   was measured (the CPU reference, the CUDA decoder and the browser).
4. Physical consistency: for every channel and every patch P_k, |sum_{i in P_k} w_i (u_hat_i - u_i)| <= tau, a declared
   tolerance, so mass and budgets are kept locally and globally.

Established error-bounded codecs meet property 3 on regular grids, and on a mesh by coding its values as a sequence, but
they produce no discrete symbols shared across patches and keep no integrals exactly; learned tokenizers produce compact
discrete symbols but take no error-bound target; the published ways to keep integrals either loosen the pointwise bound
or tighten it at a large rate cost. Tesela's own
methods close that gap (section Beyond the state of the art).

Non-goals, each something a reader could reasonably assume:

- Forecasting. The descriptions are not used to predict the next state of a field; downstream models are out of scope.
- 3D learned tokenizers. 3D grids are covered by the codec-agnostic recovery layer (BS-1) on top of the established
  codecs; the learned tokenizers run on 2D grids, the sphere grid and 2D meshes, within one 8 GB GPU.
- Divergence-free reconstruction of vector fields. A vector field is described component by component, each component
  a scalar field that keeps its own integrals (a case evaluates one scalar variable, as its manifest states); a
  solenoidal constraint is recorded as future work.
- Lossless coding. The zstandard row is a reference for the rate scale, not a product feature.

## Executive brief

The executive view of the Introduction frames the problem space for the people who run and fund simulation and
reanalysis archives, in English and Spanish, valid against the shell's `executive.schema.json` 2.1.0. It is written from
the executive research before any development and is rendered first on the Introduction.

Data file: content/executive.json

## Research basis

Five research streams were run and accepted on 2026-12-18 (classical codecs, learned codecs, domains and constraints,
datasets, executive context), with two probes measured on the development workstation. The dossiers are kept with the
coordination records of the product; each decision below names its primary source. arXiv identifiers were resolved
against the arXiv API on 2026-12-18; DOIs against Crossref the same day.

| decision | what the research found | source |
|---|---|---|
| The pointwise guarantee of every error-bounded arm is linear-scale quantization of a prediction residual into bins of width 2 eps, predicted from decoded values | SZ predicts from decompressed values and quantizes the residual into intervals of width 2 eps, so encoder and decoder predict identically and the error never exceeds eps | Tao et al. 2017, https://arxiv.org/abs/1706.03791 |
| SZ3 is run through its official Python binding, not re-implemented | SZ3 composes preprocessor, predictor, quantizer, encoder and lossless stages; interpolation and Lorenzo predictors | Liang et al. 2022, https://arxiv.org/abs/2111.02925 |
| ZFP fixed accuracy is reported with its measured, not nominal, error | The fixed-accuracy bound is conservative and not tight; it cannot hold below machine epsilon relative to the block maximum | Lindstrom 2014, https://doi.org/10.1109/TVCG.2014.2346458 |
| SPERR is the wavelet arm with a pointwise bound | CDF 9/7 wavelets with SPECK coding and an explicit outlier coder that brings every value within the tolerance | Li, Lindstrom and Clyne 2023, https://doi.org/10.1109/IPDPS54959.2023.00104 |
| Integral preservation by tightening the pointwise bound is a comparison arm (S7) | Quantity-of-interest preserving compression derives pointwise bounds from QoI tolerances | Jiao et al. 2022, https://www.vldb.org/pvldb/vol16/p697-liang.pdf |
| Integral preservation by post-processing is a comparison arm (S6) and its effect on the pointwise error is measured | A constrained post-processing kept derived quantities within NRMSE 1e-3 while the primary error rose 9 to 10% | Lee et al. 2022, https://doi.org/10.3390/app12136718 |
| The S6 projection is the equality-constrained least-squares closed form | The conservation update mu - Sigma G^T (sigma^2 I + G Sigma G^T)^-1 (G mu - b) tends to the constrained minimizer as sigma goes to 0 | Hansen et al. 2023, https://arxiv.org/abs/2302.11002 |
| The VQ-VAE arm uses an EMA codebook with a straight-through estimator | Discrete latents with a codebook, commitment loss and EMA updates | van den Oord et al. 2017, https://arxiv.org/abs/1711.00937 |
| The FSQ arms and the symbol levels of Tesela's tokenizer use finite scalar quantization | Each latent channel is bounded and rounded to a fixed number of levels; no codebook collapse, rate fixed by the levels | Mentzer et al. 2023, https://arxiv.org/abs/2309.15505 |
| Residual levels make every prefix of the symbols decodable | Residual vector quantization codes the remaining error level by level | Zeghidour et al. 2021, https://arxiv.org/abs/2107.03312 |
| The learned-predictor arm (S4) places an autoencoder inside an error-bounded quantizer | AE-SZ chooses per block between the autoencoder prediction and Lorenzo and quantizes the residual into 2 eps bins | Liu et al. 2021, https://arxiv.org/abs/2105.11730 |
| Coordinates enter the decoder through random Fourier features | Fourier features let a coordinate network represent high frequencies | Tancik et al. 2020, https://arxiv.org/abs/2006.10739 |
| The neural-field decoder uses sine activations with the omega_0 = 30 initialization | SIREN initialization keeps activations distributed independently of depth | Sitzmann et al. 2020, https://arxiv.org/abs/2006.09661 |
| The decoder is conditioned on the patch code by feature-wise affine modulation | FiLM conditions a network by per-feature scale and shift computed from the conditioning input | Perez et al. 2018, https://arxiv.org/abs/1709.07871 |
| Symbols and residuals are entropy-coded with ANS and range coders of the constriction library | Entropy coding with asymmetric numeral systems, the coder family constriction implements | Bamler 2022, https://arxiv.org/abs/2201.01741 |
| The tessellation is chosen by the Lagrangian J = D + lambda R and bottom-up pruning | Operational rate-distortion optimization in video coding with J = D + lambda R | Sullivan and Wiegand 1998, https://doi.org/10.1109/79.733497 |
| Patches are indexed by Morton keys in a quadtree or octree | Morton index by bit interleaving and 2:1 balance in adaptive octrees | Burstedde, Wilcox and Ghattas 2011, https://doi.org/10.1137/100791634 |
| Blending of overlapping patches cannot exceed the worst local error | Partition-of-unity interpolation with nonnegative weights summing to one | Cavoretto et al. 2016, https://arxiv.org/abs/1607.03278 |
| Bound-preserving recovery keeps averages while limiting values | The scaling limiter keeps the cell average and brings every value within bounds | Zhang and Shu 2010, https://doi.org/10.1016/j.jcp.2009.12.030 |
| Grid cases come from The Well and PDEBench under CC BY 4.0 | turbulent_radiative_layer_2D (384 x 128, 90 trajectories); PDEBench 2D Darcy, shallow water, diffusion-reaction (128 x 128) | Ohana et al. 2024, https://arxiv.org/abs/2412.00568 ; Takamoto et al. 2022, https://arxiv.org/abs/2210.07182 |
| Flows with geometry come from CFDBench, the mesh case from AirfRANS (ODbL, share-alike) | CFDBench interpolated 64 x 64 grids; AirfRANS RANS airfoil simulations on unstructured meshes | Luo et al. 2023, https://arxiv.org/abs/2310.05963 ; Bonnet et al. 2022, https://arxiv.org/abs/2212.07564 |
| The sphere case is ERA5 2 m temperature at 64 x 32 from WeatherBench 2 under the Copernicus licence, with cos-latitude weights | Per-variable Zarr stores, 6-hourly 1959 to 2023 | https://weatherbench2.readthedocs.io/en/latest/data-guide.html |
| 3D fields come from SDRBench and publish metrics only | SDRBench states no dataset licence and asks users to check publication conditions | Zhao et al. 2020, https://arxiv.org/abs/2101.03201 |
| The domain requirements framing the guarantees | Climate, combustion, cosmology and fusion users state fidelity requirements a codec must meet | Cappello et al. 2025, https://arxiv.org/abs/2503.20031 ; Baker et al. 2016, https://doi.org/10.5194/gmd-9-4381-2016 |
| Paired comparisons across held-out fields use the Wilcoxon signed-rank test, one pair per independent run (2026-12-24) | Ranks of paired differences without a normality assumption; the pairs must be independent, and the fields of one simulation are not | Wilcoxon 1945, https://doi.org/10.2307/3001968 |
| Requirements are written in EARS form, each with its gate | The five EARS patterns | Mavin et al. 2009, https://doi.org/10.1109/RE.2009.9 |
| The one-layer predictor of the prediction arm is the Lorenzo predictor | Its original publication, on large n-dimensional scalar fields | Ibarria et al. 2003, https://doi.org/10.1111/1467-8659.00681 |
| The prediction arm quantizes first and predicts on the integers (dual quantization) | cuSZ introduced dual quantization for error-bounded prediction | Tian et al. 2020, https://doi.org/10.1145/3410463.3414624 |
| SZ3's interpolation predictor is a spline through decoded neighbours | With four known points the not-a-knot cubic spline gives p_i = -(1/16) d_{i-3} + (9/16) d_{i-1} + (9/16) d_{i+1} - (1/16) d_{i+3}; levels run from large stride to small and every value is quantized against decompressed neighbours | Zhao et al. 2021, https://doi.org/10.1109/ICDE51399.2021.00145 |
| Symbol streams are coded with an asymmetric numeral system | The original publication of the coder family | Duda 2013, https://arxiv.org/abs/1311.2540 |
| The lossless reference of the rate scale is zstandard | A lossless data compression mechanism, specified in an informational RFC | Collet and Kucherawy 2021, https://www.rfc-editor.org/rfc/rfc8878 |
| ZFP fixed accuracy puts in force the requested tolerance rounded down to a power of two | The documented fixed-accuracy mode: the absolute error is at most 2^minexp, with minexp the floor of the base 2 logarithm of the tolerance | zfp documentation 1.0.1, https://zfp.readthedocs.io/en/release1.0.1/modes.html |
| The shape-gain patch arm builds its codebook with the generalized Lloyd algorithm and splitting | Gray's survey states the Lloyd iteration, codebook splitting and product codes, of which shape-gain is one | Gray 1984, https://doi.org/10.1109/MASSP.1984.1162229 |
| The patch principal-component arm truncates a singular value decomposition | The truncated SVD is the closest matrix of its rank in the least-squares sense | Eckart and Young 1936, https://doi.org/10.1007/BF02288367 |
| The exponential-moving-average codebook follows the published update | VQ-VAE-2 states the moving-average update of the codebook counts and sums with decay 0.99 | Razavi et al. 2019, https://arxiv.org/abs/1906.00446 |
| The patch, predictor and tokenizer codecs are taken from the published engine | The engine holds every codec behind one description contract | teselado, https://pypi.org/project/teselado/ |
| Coding the residual by regions (S-10) takes a class per quadtree leaf, chosen on coded bits with re-fitted tables, from minimum rate predictors | Lossless image coding chooses a predictor class per quadtree leaf on coded bits and re-fits the classes in an alternation | Matsuda laboratory, https://www.rs.tus.ac.jp/matsuda-lab/matsuda/mrp/index.html |
| The tree of the classed residual is pruned on a rate cost (abstract read) | Optimal pruning of a tree-structured source code under a rate, extending the pruning of classification trees | Chou, Lookabaugh and Gray 1989, https://doi.org/10.1109/18.32124 |
| A transmitted map that switches entropy trees has been used for climate fields | Two Huffman trees and a map over horizontal positions, chosen by a frequency threshold | CliZ 2024, https://doi.org/10.1109/IPDPS57955.2024.00044 |
| Differencing the integer residual of a learned base compressor before entropy coding is published | A 3D Lorenzo difference of the quantized residual of a learned compressor, under a block error measure that is not a pointwise bound | Zhu, Ranka and Rangarajan 2026, https://arxiv.org/abs/2606.05389 |
| The running error budget compared with (`running-budget`) follows the published per-value bound | The error of the region already decoded is tracked and each value is bounded by the budget left over the values left; the paper prints the signed error, the authors' code takes its absolute value | Jiao et al. 2022, PVLDB 16(4):697-710, https://doi.org/10.14778/3574245.3574255 |
| Validate and restore (`restore`) follows the published correction after decompression | Every regional quantity is checked on the decompressed field and original values are stored losslessly for the regions out of bound (Section 5.4) | Liu et al. 2025, PVLDB 18(8):2440-2453, https://doi.org/10.14778/3742728.3742739 |
| The ZFP transform is taught from its source | `fwd_lift` of zfp 1.0.1 documents a non-orthogonal four-point transform, one sixteenth of the matrix with rows (4,4,4,4), (5,1,-1,-5), (-4,4,4,-4), (-2,6,-6,2), computed with integer shifts; 2D blocks are transformed along x then y and ordered by i + j, then i^2 + j^2 | zfp 1.0.1 source, https://github.com/LLNL/zfp/blob/1.0.1/src/template/encode.c |
| ZFP fixed accuracy codes a number of bit planes set by the block exponent | In the default build the planes are min(maxprec, max(0, emax - minexp + 2 d + 2)) | zfp 1.0.1 source, https://github.com/LLNL/zfp/blob/1.0.1/src/template/codecf.c |
| One level of the CDF 9/7 transform is taught by lifting | Factoring of wavelet transforms into lifting steps | Daubechies and Sweldens 1998, https://doi.org/10.1007/BF02476026 |
| The lifting order and constants are those SPERR runs | Four lifting steps and a scaling; the constants are computed from filter taps in the header, the QccPack values kept as a comment | SPERR source, https://github.com/NCAR/SPERR/blob/main/include/CDF97.h and https://github.com/NCAR/SPERR/blob/main/src/CDF97.cpp |
| The SZ3 arm runs the library's mixed default | `ALGO_INTERP_LORENZO` tunes interpolation and Lorenzo prediction on a sample of the data and keeps the one that did better on it | SZ3 advanced guide, https://github.com/szcompressor/SZ3/blob/master/docs/advanced-guide.md |
| The fields are compressed because the archives are large | ECMWF's archive grows by roughly 480 terabytes each day and holds more than 670 billion fields | ECMWF, https://www.ecmwf.int/node/31124 |
| A file states what it holds | CMIP6 published more than 16 PB of distinct datasets; users had downloaded 782 830 files (about 1000 TB) whose metadata did not match the controlled vocabularies | Lavoie et al. 2026, https://gmd.copernicus.org/articles/19/8977/2026/gmd-19-8977-2026.html |
| Streams and header are checked by CRC-32 | The CRC-32 of the gzip format, with sample code; the formal definition is referred to ISO 3309 and ITU-T V.42 | Deutsch 1996, https://www.rfc-editor.org/rfc/rfc1952 |

Two probes run on the development workstation on 2026-12-18 decided the declared decoder tolerance and the refinement
strategy: a FiLM-sine decoder differs between the CPU and the CUDA build by at most 1.5e-7 of the value range, and the
projection with refinement keeps the bound and the patch sums at 1.2 to 4.3% of rate for 16 x 16 and 32 x 32 patches on
synthetic power-law fields at a bound of 1e-3 of the range (up to 30% at 1e-2 on the smoother field), against about one
bit per value for halving the quantization step.

UNVERIFIED: the original papers of Linde, Buzo and Gray 1980, Chou, Lookabaugh and Gray 1989 and Sullivan and Baker 1994
could not be opened; the generalized Lloyd algorithm and tree pruning are taken from Gray 1984 and Sullivan and Wiegand 1998.

## Sizing and contracts

The design rests on the two artifacts of contract-first delivery (ADR-0080): the sizing, kept with the coordination
records (the boundaries of the catalog, ten parallel units with disjoint write scopes, the technology matrix and the measured machine
limits), and the contract catalog, kept here, [`docs/contracts/catalog.md`](../contracts/catalog.md). Every boundary is a
catalog row with one schema file, an example, a test on each side, its missing-data behavior, a provider and a swap test.

- Source manifest (`tesela.source-manifest/v1`): every downloaded file with its URL, size, SHA-256, licence and the date
  it was fetched; ingest refuses a file whose size or checksum differs.
- Field record (`tesela.field/v1`): values (N x C, float32 or float64), channel names and units, the domain reference;
  domain (`tesela.domain/v1`): kind (grid, latlon, mesh2d, pointcloud), points, quadrature weights, grid shape or cells,
  content hash.
- Split manifest (`tesela.split/v1`): the frozen train, valid and test members of every case, with the seed and the rule.
- Description (`tesela.description/v1`): a binary container whose JSON header (codec, version, eps, tau, delta, domain
  hash, tree, stream table with exact bit counts) is validated by schema; the streams are opaque bytes.
- Checkpoint manifest (`tesela.checkpoint/v1`): model id, method, training data hash, hyperparameters, metrics on
  validation, file hash, licence of the training data.
- Result record (`tesela.result/v1`): method x case x eps x field: bits per value by stream, max error over eps, relative
  L2, the relative L2 error under the cell weights (`rel_l2_weighted`), the share of the radial spectrum kept within 1
  percent (`spectrum_kept`), PSNR, worst patch integral error over tau, encode and decode time, platform and, where the
  row codes a classed residual, the classes and the bits of their map and symbols (`residual_classes`).
- Method matrix (`tesela.matrix/v1`): the complete method x case x eps summary with medians, bootstrap intervals and the
  paired tests of the declared criteria. Statistics (decided 2026-12-24, before the full bake, because several evaluated
  fields of the cavity and trl2d cases come from one simulation and resemble each other): the unit of evidence is the
  independent run (one simulation or trajectory, one draw, one time step of a reanalysis subsampled in time, one volume).
  Every field record and result record carries its run id; each interval draws the runs with replacement, takes all the
  fields of each drawn run and computes their median (2000 resamples, seed 0; one field per run is the plain field
  bootstrap), the Wilcoxon test takes one pair per run (the mean bits of the run's paired fields), fewer than two runs
  give no p with the reason, a set cut from one volume resamples its blocks and says that its interval describes that run
  only, and every cell, comparison and ablation row states its runs (`n_runs`). The point estimates stay the medians over
  fields.
- Case bundle (`tesela.case-bundle/v1`): what the web needs for one published case: the field, the tessellation, the
  decoded prefixes, the prediction, the residual codes and the certified bounds, with one offset per region (offset
  mechanism) or the patch integrals (projection); where the main description splits its residual into classes, the class
  of every value (`residual.class`) with the block `classes`.
- Recovery fixture (`tesela.recovery-fixture/v1`): inputs and the Python reference outputs of the recovery, for the
  TypeScript parity test. Since 2026-12-24 it names its mechanism (`offset` or `projection`), and both mechanisms go
  through the same runner.
- Tolerance sweep (`tesela.tolerance/v1`, `data/derived/tolerance.json`, added 2026-12-24): what a tighter or looser
  integral costs with each way of holding it. Every 2-D case at the bound 1e-3, integral tolerances of 0.3, 0.1, 0.03,
  0.01 and 0.003 of eps W, on up to 12 held-out fields a case (the first field of every run, then the second), for the
  certified recovery, its projection, the tightened bound, the running budget and the exact restore, with Lorenzo as the
  reference. A codec that refuses a tolerance is a not-measured point with its reason.
- Readiness and executive: the template's readiness document and the shell's executive schema.

## Visualization catalog

| id | question | data contract | kind | interactions | linked views | placement |
|---|---|---|---|---|---|---|
| V1 | Where does the description spend its symbols on this field? | `tesela.case-bundle/v1`: field values, domain points and cells, tessellation leaves with their levels and bits | The system: the field drawn on its own domain (grid image, airfoil mesh, and a 3D globe for the sphere case) with the tessellation drawn over it, each patch shaded by its bits | Select a patch; toggle original, recovered and error; pick the channel; zoom and pan; on the globe rotate | V2 patch detail, V4 progressive recovery, V5 projection at work | App stage of every case and story step Describe |
| V2 | What does one patch carry and how is it recovered? (2026-12-24) | `tesela.case-bundle/v1` 2.x and the live lane: the patch's mean and gain, its prefix decodes, the prediction, the codes and the offset of its region, the recovered value and the integral of the region in the source and in the recovery | The key component: one patch opened in layers (mean and gain, prefixes, prediction, codes and offset, recovered value, integral), each with its numbers; a base that predicts from its codes says there is no prediction to draw | Step through the layers; hover a point for its value at each layer; compare against the original | V1 field, V4 prefix, V5 offsets | App side panel and story step Describe |
| V3 | What does each method pay in bits for a given error? (2026-12-24) | `tesela.matrix/v1` 4.0.0: bits per value against the largest error over eps, the relative L2 error with the quadrature weights (`rel_l2_weighted`) or the share of wavenumbers whose power stays within 1 % (`spectrum_kept`, grids only), the plain relative L2 in the hover line; the radial power spectrum of the selected recovery; `tesela.tolerance/v1` for what a tighter integral costs | Domain diagram: the rate-distortion plane with one curve per method, the spectrum ratio panel with its 1 % band and the last wavenumber kept, and on the Benchmark page the figure of bits over Lorenzo against the tolerance share with its table | Hover a point for its method, eps and stream breakdown; toggle methods; switch the distortion axis; pick the case of the tolerance figure | V6 comparison, V1 field | App Compare view, Benchmark page and story step Decide |
| V4 | How fast does the error fall as more symbols arrive, and what bound is certified at each prefix? | `tesela.case-bundle/v1`: per prefix the bits so far, the measured max error and the certified bound per patch | Dynamics: error against bits with the current prefix as the now line and the certified bound as a band | Drag the prefix slider; play the arrival of levels; pause on any input | V1 field, V2 patch | App stage panel and story step Recover |
| V5 | How does the recovery hold the region's integral without leaving the bound? (2026-12-24) | The live lane: the TypeScript recovery by offsets on `tesela.case-bundle/v1` 2.x and `tesela.recovery/v1` 2.0.0 at the tolerance of the rail; the region integral error of each of the K offsets and the errors of the region's values at the offset shown; the pruning record of the tessellation | Method at work: E(j) over tau against the offset with the band, the conserving offsets and the one taken, beside the value errors over eps and the pruning tree | Scrub or play the offsets; select a region; change the tolerance and rerun live | V1 field, V2 patch, V4 bound | App Certify view and story step Certify |
| V6 | Which method meets the requirement at the lowest rate? | `tesela.matrix/v1`: medians with bootstrap intervals over independent runs per method, case and eps, the declared criteria and their paired tests (one pair per run), with the run count of each | Comparison and decision: small multiples per case on shared axes, the deltas labelled with their intervals and the method recommended per requirement | Pick the requirement (bound only, bound and integrals, prefix bounds); sort; hover for the interval | V3 rate-distortion, V1 field | App Benchmark view and story step Decide |

The story has five steps, declared in `product.json` (`showcase.story_routes`): Measure (the field and its integrals),
Describe (tessellation and symbols), Recover (prefix by prefix), Certify (bound and integrals checked on the recovered
field), Decide (the comparison). Every number in a step comes from the exported artifacts of the release.

## Technology and versions

Every pinned dependency of the Python requirement files and of `frontend/package.json`, with the version installed and
verified on 2026-12-18 on its package index; `scripts/check_tech_matrix.py` fails when a pin and this table disagree.

| component | package | version | use | alternative considered |
|---|---|---|---|---|
| engine | teselado | 0.1.6 | the methods: domains, trees, quantizers, codecs, learned tokenizers, certified recovery, tessellation, metrics | an internal package, forbidden by the no-internal-packages rule |
| engine | numpy | 2.5.5 | arrays everywhere | none |
| engine | scipy | 1.18.1 | cKDTree neighbourhoods on point sets, statistics, linear algebra | torch_geometric, rejected: its extensions have no Windows wheels for torch 2.16 |
| data | h5py | 3.16.0 | reads The Well and PDEBench HDF5 files | none: the datasets are HDF5 |
| data | hdf5plugin | 7.1.0 | SZ3, ZFP and SPERR filters (the SPERR arm) | standalone SPERR, rejected: no Python package |
| data | numcodecs | 0.17.1 | the Blosc codec of the Zarr chunks the ERA5 reader decodes (the chunks are downloaded as files; no Zarr library reads them) | none |
| data | meshio | 5.3.5 | reads the AirfRANS VTK meshes | pyvista, rejected: a rendering stack for reading |
| codecs | pysz | 1.1.0 | the SZ3 arm through its official binding | the SZ3 CLI, rejected: a subprocess per field |
| codecs | zfpy | 1.0.1.post0 | the ZFP arm | none |
| codecs | zstandard | 0.26.0 | the lossless reference row | gzip, rejected: slower and weaker |
| codecs | constriction | 0.5.0 | ANS and range coding of symbols and residuals | a hand-written arithmetic coder, rejected: a reviewed library exists |
| learned | torch | 2.16.0 | the learned tokenizers and their training (CUDA 13.2 build in the GPU lane) | JAX, rejected: no Windows CUDA wheels |
| learned | vector-quantize-pytorch | 1.34.1 | VQ with EMA codebook, FSQ, residual FSQ, residual VQ | own implementations, rejected: the reference implementations exist |
| learned | einops | 0.8.2 | tensor rearrangements of the tokenizers | none |
| notebooks | matplotlib | 3.11.2 | the figures of the notebooks | none |
| notebooks | nbclient | 0.11.0 | executes a notebook top to bottom in a fresh kernel | nbconvert --execute, rejected: heavier |
| notebooks | nbformat | 5.11.1 | reads and writes the notebook format | none |
| notebooks | ipykernel | 7.4.0 | the kernel of the notebooks | none |
| tests | pytest | 9.1.1 | the pipeline, contract and guard tests | unittest, rejected: no parametrisation |
| lint | ruff | 0.15.18 | lint | flake8 plus isort, rejected: two tools for one |
| contracts | jsonschema | 4.26.0 | validates every document against its schema file | fastjsonschema, rejected: draft support |
| contracts | openapi-spec-validator | 0.9.0 | validates the dormant API document | none |
| API | fastapi | 0.143.0 | the dormant `app/`, run by the API contract tests | flask, rejected: no response models |
| API | httpx | 0.28.1 | the test client of the dormant `app/` | requests, rejected: FastAPI's test client needs httpx |
| shell | @fasl-work/caos-app-shell | 0.26.8 | the shared app shell (pinned exactly, ADR-0078) | a hand-rolled shell, forbidden by ADR-0078 |
| web | react | 19.3.0 | the UI | none: the shell requires it |
| web | react-dom | 19.3.0 | the UI renderer | none: the shell requires it |
| web | react-router | 8.5.3 | declarative browser routes | none |
| web | zustand | 5.0.15 | the workbench selection store | redux, rejected: one store of a few keys |
| web | katex | 0.19.1 | equations on the pages | MathJax, rejected: heavier |
| web | lucide-react | 1.52.0 | icons | the shell's own set where it has one |
| web | uplot | 1.6.32 | the interactive curves | a static SVG, rejected: no hover or zoom |
| build | vite | 8.3.5 | bundler and dev server | webpack, rejected: slower |
| build | @vitejs/plugin-react | 6.1.1 | the React transform for vite | none |
| build | typescript | 5.9.3 | type check of the web and the generated contract types | none |
| build | openapi-typescript | 7.13.0 | generates `contract.gen.ts` | hand-written types, rejected: they drift |
| build | minimatch | 11.0.10 | patched glob dependency for the contract generator | none |
| build | @types/node | 24.19.1 | types of the build scripts | none |
| build | @types/react | 19.3.0 | types of React | none |
| build | @types/react-dom | 19.3.0 | types of React DOM | none |
| tests | vitest | 5.0.3 | the web unit tests | jest, rejected: needs a transform |
| gate | playwright | 1.66.0 | the measured UI gate (`npm run gate`), local only | cypress, rejected: heavier install |

The table is reconciled with the pins by `scripts/check_tech_matrix.py` at every unit that adds a dependency.

## Resources

The budget of each stage on the development workstation (Windows 11, one 8 GB laptop GPU shared with other jobs). What each
stage took is in [`measured-resources.md`](measured-resources.md), written by `scripts/measure_resources.py` from the records of
the runs; the CI compares its table of the committed artifacts with the tree.

| stage | memory | disk | time | where it runs |
|---|---|---|---|---|
| ingest (downloads of every case) | under 2 GB | about 50 GB in the data root | hours, network bound | workstation, never CI |
| bake (encode and decode every method x case x eps on the held-out fields) | under 8 GB | under 5 GB of results in the data root, at most 120 MB exported and 25 MB per bundle (`scripts/check_artifacts.py`) | hours | workstation, never CI |
| training (the learned tokenizers, one at a time) | under 2.5 GB of GPU memory, under 8 GB of RAM | under 2 GB of checkpoints in the models root | under 2 hours per model | workstation GPU, never CI |
| tests (pytest and vitest) | under 2 GB | temporary files only | minutes | workstation and CI (no training, no data) |
| build (`npm run build`) | under 1 GB | the exported tree plus under 10 MB of pages in `frontend/dist` | under a minute | workstation and CI |
| deploy payload (GitHub Pages) | none | the size of `frontend/dist`, under the 1 GB limit of a Pages site | one Pages deploy | CI after main |

## Lanes

- Offline: `data-pipeline/run.py` runs ingest, preprocess, split, features, train, infer, evaluate, export and validate
  on the workstation; CI never trains and never downloads data (ADR-0074).
- Replay: the exported matrix, curves, maps and case bundles, copied into the site and fetched with the version in the
  address.
- Live: the recovery runs in the browser on the published case bundles: residual dequantization with the region's
  offset (v = p + (s q + o), with no difference from the Python reference on the recovery fixtures), the projection for
  a base without a residual grid (within the declared decoder tolerance), and prefix composition with the certified
  bounds. Revised 2026-12-24 with BS-1.

## Method ladder

| id | tier | method | acceptance criterion | gate |
|---|---|---|---|---|
| C-0 | classical | Lossless reference: zstandard on the raw floats | Decodes bit-exactly on every case; its bits per value bound the rate scale | `tests/methods/test_established.py::test_lossless_reference_is_exact` |
| C-1 | classical | Lorenzo predictor with linear-scale error-bounded quantizer and adaptive entropy coding | Max error over eps at most 1 on every held-out field of every case and bound | `tests/methods/test_established.py::test_lorenzo_bound_holds` |
| C-2 | classical | SZ3 interpolation and Lorenzo prediction through its official binding | Max error over eps at most 1 on every held-out field of every case; the measured rate is recorded; on a mesh, the order in which it receives the values chosen on validation at each bound | `tests/methods/test_established.py::test_sz3_bound_holds` |
| C-3 | classical | ZFP fixed accuracy | Max error over eps at most 1 on every held-out field of every case, the measured max reported; on a mesh, the order of the values chosen on validation at each bound | `tests/methods/test_established.py::test_zfp_bound_holds` |
| C-4 | classical | SPERR wavelet coding with outlier correction | Max error over eps at most 1 on every 2-D and 3-D field on a regular or latitude-longitude grid | `tests/methods/test_established.py::test_sperr_bound_holds` |
| C-5 | classical | Patch principal components with error-bounded residual | Max error over eps at most 1; the patch size chosen on validation at each bound; the encoder chooses the number of components of every field | `tests/methods/test_established.py::test_patch_pca_bound_holds` |
| C-6 | classical | Shape-gain vector quantization of patches by generalized Lloyd with splitting, with error-bounded residual | Max error over eps at most 1; codebook trained on train fields only, its size and the patch size chosen on validation at each bound | `tests/methods/test_established.py::test_shape_gain_vq_bound_holds` |
| C-7 | classical | Legendre polynomial patch fits with error-bounded residual, on any domain | Max error over eps at most 1 on grid, sphere and mesh cases; exact on polynomial fields of its degree; the patch size chosen on validation at each bound | `tests/methods/test_established.py::test_legendre_exact_on_polynomials` |
| S-1 | sota | Convolutional VQ-VAE tokenizer with EMA codebook, k-means initialization and dead-code reset, with error-bounded residual | Max error over eps at most 1; codebook usage and perplexity reported on test fields | `tests/methods/test_learned.py::test_vqvae_tokenizer_bound_holds` |
| S-2 | sota | Convolutional FSQ tokenizer with error-bounded residual | Max error over eps at most 1 | `tests/methods/test_learned.py::test_fsq_tokenizer_bound_holds` |
| S-3 | sota | Residual FSQ tokenizer with error-bounded residual | Max error over eps at most 1; every prefix of levels decodes | `tests/methods/test_learned.py::test_residual_fsq_prefixes_decode` |
| S-4 | sota | Autoencoder prediction inside the linear-scale error-bounded quantizer | Max error over eps at most 1 | `tests/methods/test_learned.py::test_learned_predictor_bound_holds` |
| S-5 | sota | Set encoder with Fourier features, FSQ levels and a FiLM-conditioned sine decoder on a fixed tessellation, with error-bounded residual, on any domain | Max error over eps at most 1 on grid, sphere and mesh cases; the best fixed patch size chosen on validation at each bound | `tests/methods/test_learned.py::test_set_field_tokenizer_bound_holds` |
| S-6 | sota | Integral preservation by equality-constrained least-squares projection of the decoded field | Patch integrals within tau; its pointwise errors measured and reported | `tests/methods/test_conservation.py::test_least_squares_projection_keeps_integrals` |
| S-7 | sota | Integral preservation by a pointwise bound tightened until the patch integrals are within tau | Patch integrals within tau and max error within the tightened bound | `tests/methods/test_conservation.py::test_tightened_bound_keeps_integrals` |
| S-8 | sota | Running budget of the region error: each value takes its bound from the error budget its region has left, over the Lorenzo prediction (Jiao et al. 2022), at its best measured setting | Max error over eps at most 1 and every region integral within tau on every held-out field of every case and bound where it runs | `tests/methods/test_conservation.py::test_running_budget_keeps_bound_and_integrals` |
| S-9 | sota | Exact restore: the Lorenzo description, then source values stored exactly in every region out of tolerance (QPET, Liu et al. 2025) | Max error over eps at most 1 and every region integral within tau on every held-out field of every case and bound where it runs | `tests/methods/test_conservation.py::test_restore_keeps_bound_and_integrals` |
| S-10 | sota | Lorenzo coded by regions: a quadtree over the residual whose leaves each take one entropy table, chosen on coded bits (the minimum rate predictor idea of Matsuda et al., pruned as in Chou, Lookabaugh and Gray), applied here to error-bounded residuals | Max error over eps at most 1 on every held-out field of every case and bound; on every field and bound at most the bits of C-1; at every bound a median ratio to C-1 of at most 0.90 on at least three of the six counted cases | `tests/methods/test_established.py::test_classed_residual_bound_holds` |
| BS-1 | beyond | Certified conservative recovery: in every region one of K offsets of the base quantizer keeps the region integral within tau, with no projection at decode (box-constrained projection for a base without a residual grid); also measured over Lorenzo coded by regions (certified-classes) and, by projection, over SPERR (certified-sperr) | On every held-out case and eps: max error over eps at most 1 for 100% of values on the CPU, CUDA and browser decoders; every patch integral within tau; median rate overhead over the base codec at most 5%; median rate at least 30% below S-7; the projection keeps both guarantees on every platform measured, with its median rate over Lorenzo stated; median rate at most 1.10 times that of the same offsets chosen for rate alone on the six grid and mesh cases at 1e-3 and 1e-4; median rate below the projection over Lorenzo on at least 9 of the 10 cases at every bound | `tests/methods/test_certified.py::test_bound_and_integrals_hold_under_decoder_perturbation` |
| BS-2 | beyond | Bound-targeted tessellation with certified prefixes: tree and symbol levels chosen by bottom-up pruning of the total coded bits under the pointwise bound, with a certified bound per patch and prefix; ablated with a plain residual (tessellation-plain-residual) and with no learned symbol (tessellation-no-symbols) | At the same eps, median total bits at least 10% below S-5 at its best fixed patch size with paired Wilcoxon p below 0.01 (one pair per run, decided 2026-12-24 before the full bake) on at least 4 of the 6 grid and mesh cases; zero violated prefix bounds; median certified over measured bound at most 1.25; the coding of the residual by regions gives at least half of the gain over Lorenzo on at least 4 of the 6 cases at 1e-3 and 1e-4; less than half of the descriptions of the 6 cases keep a learned symbol, at every bound | `tests/methods/test_tessellation.py::test_pruning_minimizes_coded_bits_and_prefix_bounds_hold` |

## Cases

Ten cases from six sources, each run on its held-out fields at eps of 1e-2, 1e-3 and 1e-4 of the value range of the
case's training fields (30 case variants). The test members are never used for tuning; every shape and count is re-read
from the files at ingest. The parameters a row takes from data are chosen on validation fields, at each bound apart.

The region tolerance is tau = 0.01 eps W, with W the weight of a region of 16 x 16 values. On a regular grid W is the
cell area times 256. On the sphere grid and on meshes, the weights vary from region to region, so W is the weight of
the heaviest region. The certified recovery needs tau above its decoder tolerance times every region's weight, and a
mesh graded toward its far field breaks that when tau is scaled by the mean weight.

| case | source and licence | field and domain | split |
|---|---|---|---|
| trl2d | The Well turbulent_radiative_layer_2D, CC BY 4.0 | density on a 384 x 128 grid (stored x by y, 128 x 384) | official train, valid and test files |
| darcy | PDEBench 2D Darcy, beta 1.0, CC BY 4.0 | pressure on a 128 x 128 grid | samples 80/10/10 in file order (independent draws) |
| swe | PDEBench 2D shallow water, CC BY 4.0 | water depth on a 128 x 128 grid | whole flows (the trajectories whose fields are copies of one another are one flow), taken at fixed positions: 74,437 training, 15,049 validation and 11,514 test fields |
| diffreact | PDEBench 2D diffusion-reaction, CC BY 4.0 | activator on a 128 x 128 grid | trajectories 80/10/10 |
| cavity | CFDBench cavity, Apache-2.0 tag | x-velocity u on a 64 x 64 grid | whole flows (runs with one Reynolds number in containers of one shape), two of every ten of each kind held out (one validation, one test) |
| era5 | WeatherBench 2 ERA5, Copernicus licence | 2 m temperature on the 64 x 32 sphere grid, cos-latitude weights | years 1979-2015, 2016-2017, 2018-2022 |
| airfrans | AirfRANS, ODbL 1.0 | pressure on unstructured meshes, cell-area weights | the official full task |
| nyx | SDRBench Nyx, no licence stated | baryon density on a 512^3 grid | spatial halves; metrics only |
| miranda | SDRBench Miranda, no licence stated | density on a 256 x 384 x 384 grid | spatial halves; metrics only |
| isabel | SDRBench Hurricane ISABEL, no licence stated | pressure on a 100 x 500 x 500 grid | spatial halves; metrics only |

The web publishes case bundles only for the CC BY 4.0, Apache-2.0 and Copernicus cases, and for AirfRANS with its ODbL
notice; SDRBench cases publish metrics.

## Oracles

None of these is a model judging a model:

- The bound: max_i |u_i - u_hat_i| computed from the original and the recovered field, against eps, for every result.
- The integrals: sum_{i in P_k} w_i (u_hat_i - u_i) computed from the weights, against tau, for every patch.
- Round trips: the description container and every entropy-coded stream decode to the bytes and symbols written.
- Exactness on known fields: a constant field costs no residual; a polynomial field of degree p is recovered exactly by
  the Legendre fit of degree p; the projection of a feasible field equals the solution of the same problem by a generic
  quadratic-programming solver on small instances.
- Parity: the Python recovery is the reference for the TypeScript recovery, within the declared decoder tolerance.

## Beyond the state of the art

**BS-1 Certified conservative recovery.** Hypothesis: a recovery layer can keep a user-chosen pointwise bound and the
integral of every patch to a declared tolerance at once, on any error-bounded base codec and any decoder platform within
a measured tolerance delta, for a few percent of rate, where the published alternatives either break the pointwise bound
(projection after decoding) or pay a large rate (tightening the bound until the integrals hold). Method, the offset
mechanism: let the base predict p_i, quantize the residual with step s = 2 eps_q and give every region one offset o among
K values o_j = (j - floor(K/2)) s / K, so that the decoder computes v_i = p_i + (s q_i + o). For a region of weight W and a
tolerance T on its summed error, K >= s W / (2 T) guarantees that some offset keeps the summed error within T: the errors
over the K offsets average at most s W / (2 K) in magnitude and grow by at most s W / K from one offset to the next, so they
cannot jump over the band. The pointwise error stays at most eps_q whatever the offset. The choice: among the offsets that
hold the region the encoder takes the one that codes cheapest (the bits of the symbols it changes and of the offset
index), and keeps the smallest of that assignment, the one closest to zero and the one of smallest errors. For a base
without a residual grid, for three functionals a region and for more than 4096 offsets the recovery is the projection:
the encoder stores the patch integrals quantized to tau and the decoder projects the base reconstruction onto
{v : sum_{i in P_k} w_i v_i = m_k, |v_i - v0_i| <= b}, so the bound holds whatever the platform computes. Evaluation: the
declared criterion of its ladder row, against S-6 and S-7, with S-8 and S-9 beside them, on every case and bound; it is
refuted if a violation appears on a measured platform or if the median overhead exceeds 5%.

Revised 2026-12-24, before the full bake, on validation fields: the projection alone coded Darcy at 1.187, 1.021 and
1.035 times Lorenzo (e1e-2, e1e-3, e1e-4), above the 1.05 of the criterion at the loosest bound, and the offsets coded it
at 0.947, 0.957 and 0.980. The projection stays as a measured row of its own, the criterion's limits do not change, and
the criterion is read on every case and bound, not as one median over all of them.

Declared 2026-12-25, before the full bake, two criteria that say what the integrals cost and which mechanism to use. The
certified recovery is at most 1.10 times the same offsets chosen for rate alone, on the six grid and mesh cases at 1e-3 and
1e-4 (`certified-price-of-integrals`). The limit comes from validation fields, where the largest median ratio in that scope
was 1.031. The scope leaves out what exceeded ten percent on those fields, and those ratios are reported with no limit: 1.235
on diffusion-reaction, 1.103 on the radiative layer and 1.101 on the cavity at 1e-2, 1.110 on one Isabel block at 1e-2, and
1.243 and 2.175 on one Nyx block at 1e-3 and 1e-4. The offsets code less than the projection over Lorenzo on at least nine of the ten cases at every bound
(`certified-offsets-below-projection`). It rests on Darcy's validation fields and on the first bake of 2026-12-18, which
measured the projection on the held-out fields of the ten cases and Lorenzo on eight of them, where the projection cost 1.30 to
2.83 times Lorenzo at 1e-2 and up to 1.42 and 5.26 times at 1e-3 and 1e-4.

Held-out fields read before the full bake (stated 2026-12-25): that first bake; up to twelve fields of the radiative layer while
the anchor, the grid offsets and the shares of the projection were designed; four fields each of four cases with the first
set-field networks; the fields of the radiative layer and of the cavity with Lorenzo, SZ3 and ZFP, for the unit of evidence; and
the methods implemented at the time on all 36 fields of the radiative layer, four times between 2026-12-21 and 2026-12-24, and
on the 36 new fields of the cavity once, to test the code. In the last ones the projection cost 1.21 times Lorenzo before the
grid offsets (median over the bounds) and 1.05 with them at 1e-3 on the radiative layer, and 1.07 at 1e-3 on the cavity, above
the limit. No limit moved after any of these readings.

Revised 2026-12-25: the parameters of the tuned rows are chosen at each bound, and the order in which SZ3 and ZFP receive a
mesh is chosen with them; until then the parameters were chosen at 1e-3 alone, and the mesh was always given along a Morton
curve. The candidates grew as well: patches of 4 for the Legendre and principal-component coders, and 64 shapes for the shape
codebook. An independent review of the measurement asked for it, because a value chosen at one bound puts the published methods
at a disadvantage at the other two. By then every row of the
radiative layer, Darcy, diffusion-reaction and ERA5 had been measured once on its held-out fields, and part of AirfRANS, with
the earlier values and with an engine that gave SPERR the sides of an array in the wrong order. Those records are discarded and
the seven two-dimensional cases are measured again whole. The change reaches the published rows with a patch size, SZ3 and ZFP on
the mesh, the recovery over the set-field tokenizer and the two ablations with a fixed tessellation. The certified recovery
over Lorenzo and the tessellation take no parameter from the selection, and no limit moved. S-5 is the comparator of BS-2 at its
best validated size, so at 1e-2 and 1e-4 that criterion can now be read against another size of S-5 than the one chosen at 1e-3.

A criterion is not met when a cell it reads, among the cases and bounds it counts, failed, was not measured or is absent from the matrix. A gap outside that
scope does not decide it.

**BS-2 Bound-targeted tessellation with certified prefixes.** Hypothesis: choosing the tessellation and the number of
symbol levels per patch by the total coded bits under the pointwise bound, rather than by a fixed patch size, lowers the
rate of a learned description on fields whose detail is uneven, and a certified bound per patch and prefix lets a
truncated description carry its own error bars at about one byte per patch and level. Method: for each node of the
quadtree, octree or k-d tree, J_leaf(n) is the smallest total of symbol bits and residual bits over the number of levels,
J_split(n) is the sum of the children's J* plus one bit, J*(n) = min(J_leaf, J_split), pruned bottom-up on the actual
coded costs; per patch and prefix the encoder stores max_i |u_i - u_hat^(l)_i| + delta rounded up on a logarithmic grid.
Evaluation: the declared criterion of its ladder row against S-5 at its best validated fixed patch size; it is refuted
if the median saving is under 10% or a prefix bound is violated.

Revised 2026-12-24, before the full bake, on validation fields: at these bounds the learned symbols rarely pay their
bits. The tree the guard keeps is in most fields a uniform tiling that carries patch statistics and the classes of the
residual, with no symbol. The ablations of this row separate the two effects. The class tree, its pruning on coded bits
and the use of several tables are credited to the minimum rate predictors of Matsuda et al. and to Chou, Lookabaugh and
Gray; none of them is a proposal of this product.

Declared 2026-12-25, before the full bake, two criteria that say where the gain comes from, with sizes taken from validation
fields. Of what the tessellation saves over Lorenzo, the residual coded by regions gives at least half with no learned part, on
at least four of the six counted cases at 1e-3 and 1e-4 (`residual-coding-share`: one minus the median ratio of Lorenzo coded
by regions, over one minus the median ratio of the tessellation; a case with no gain counts against it, and a value above one
means that the learned part gives some of the gain back). At every bound, less than half of the tessellation's descriptions of
the six cases keep a learned symbol (`learned-symbols-rare`).

Each proposal is covered by a level 4 notebook in each language and has a manuscript of its own; the full Tesela codec
(BS-2 with BS-1 as its recovery) is reported as its own row of the matrix.

## Deploy driver

GitHub Pages at `tesela.fasl-work.com`: a static site with every artifact committed, no secret and no server; the live
lane runs in the browser on the published case bundles. The target is written in `deploy/TARGET` and checked by
`scripts/check_deploy_place.py`; the DNS record is created by the domain owner.

## Risks and kill criteria

- Risk: the learned description loses to SZ3 in rate at tight bounds. Kill: none; it is reported as measured, and the
  proposed criteria are stated against the current learned arms and the conservation arms.
- Risk: BS-1 costs more than 15% of rate on a case. Kill: the case blocks the release until refinement is revised.
- Risk: BS-2 misses its criterion on more than two cases. Kill: the method is not delivered until it meets it.
- Risk: a decoder platform deviates beyond delta. Kill: the bound is claimed only for the platforms measured; the
  platform is listed as unsupported until delta is re-measured.
- Risk: a licence is broken by a published artifact. Kill: `scripts/check_artifacts.py` refuses a case bundle whose
  case is not published by licence.
- Risk: the two recovery implementations drift. Kill: the parity test on the recovery fixtures fails.
- Risk: the site looks right and is not. Kill: the measured gate (`npm run gate`) fails before a deploy.

## ADR fit

| ADR | Rule | Carried by |
|---|---|---|
| ADR-0057 | the product repository archetype: stages, lanes, contracts | `data-pipeline/`, `docs/contracts/catalog.md` |
| ADR-0058 | architecture modal, five themed bilingual tabs | `frontend/src/architecture/` |
| ADR-0061 | the engine published to PyPI by trusted publishing | the engine's [publish workflow](https://github.com/fsantibanezleal/CAOS_Teselado/blob/main/.github/workflows/publish.yml) |
| ADR-0069 | full scientific repository: complete method x case matrix, offline, replay and live lanes | this SDD, `data-pipeline/pipeline/stages/export.py` (the matrix and its criteria), `data-pipeline/run.py` (`platforms`: the CUDA and browser decoders), `tests/methods/` |
| ADR-0070 | Focus mode for the App: a workbench opens the open group of a case in the full viewport | the workbench `focus`, `npm run gate` with `--require-focus` |
| ADR-0071 | the page is the viewport; one tab row; drawing at least 60% of the App viewport, 80% in Focus | the shell's `CaseWorkbench`; the gate (G5, G6, G18) |
| ADR-0074 | CI runs cheap checks only, never training or downloads | `.github/workflows/ci.yml`, `scripts/check_ci_budget.py` |
| ADR-0075 | every requirement names its gate | `docs/design/features/`, `scripts/check_sdd.py` |
| ADR-0078 | rules live in the base | shell 0.26.8 pinned exactly, the template |
| ADR-0080 | contract-first delivery: catalog, schemas, providers, declared states, readiness | `docs/contracts/`, `tests/contracts/`, `scripts/check_contracts.py` |
| ADR-0082 | V1 to V6 and a five-step story | the catalog above, `product.json` `showcase.story_routes`, the story check |
