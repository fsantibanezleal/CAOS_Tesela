# Methodologies

These pages answer three questions about Tesela: what problem is solved, how every method works (with its equations, its guarantee and its failure modes), and how methods are compared. No page states a measured rate, error, ranking or time; those are in the method matrix (`data/derived/matrix.json`) and on the Benchmark page of the site.

## Reading order

1. [The problem and the guarantees](methodologies/01_problem-and-guarantees.md): the field, the description, the pointwise bound, the region integrals and the certified prefixes.
2. [Prediction and entropy coding](methodologies/02_prediction-and-entropy-coding.md): the lossless reference, Lorenzo, the entropy coder, the residual coded by regions and SZ3.
3. [Transform coding](methodologies/03_transform-coding.md): ZFP and SPERR.
4. [Patch dictionaries](methodologies/04_patch-dictionaries.md): patch principal components, shape-gain vector quantization and Legendre fits.
5. [Learned tokenizers](methodologies/05_learned-tokenizers.md): VQ-VAE, FSQ, residual FSQ, the autoencoder predictor and the set-field tokenizer.
6. [Keeping regional integrals](methodologies/06_keeping-regional-integrals.md): the published ways of holding the integrals.
7. [Certified conservative recovery](methodologies/07_certified-conservative-recovery.md): Tesela's recovery layer.
8. [Bound-targeted tessellation](methodologies/08_bound-targeted-tessellation.md): the adaptive tree and the recovery over it.
9. [Measures and statistics](methodologies/09_measures-and-statistics.md): what is measured and how it is compared.

A reader who wants the guarantees can read pages 1, 7 and 8. A reader who wants to know how a comparison is made can read page 9.

## Every method

The identifier is the one the method matrix uses, as listed in `data-pipeline/pipeline/methods.py`. The guarantees are those stated by construction: P is the pointwise bound, I the region integrals and C the certified prefixes. The domains are G (regular grid), S (latitude-longitude grid), M (triangle mesh) and Pc (point cloud). A method runs on a case only if the case's domain is listed and, where a dimension is given, the case has that number of dimensions (`data-pipeline/pipeline/stages/evaluate.py`).

| Method | Identifier | Page and section | Domains (dimensions) | Holds |
|---|---|---|---|---|
| Lossless reference | `zstd` | [2, section 1](methodologies/02_prediction-and-entropy-coding.md#1-lossless-reference) | G, S, M, Pc | exact |
| Lorenzo predictor | `lorenzo` | [2, section 2](methodologies/02_prediction-and-entropy-coding.md#2-lorenzo-predictor) | G, S, M, Pc | P |
| Lorenzo coded by regions | `lorenzo-classes` | [2, section 4](methodologies/02_prediction-and-entropy-coding.md#4-residual-coded-by-regions) | G, S, M, Pc | P |
| Interpolation and Lorenzo prediction (SZ3) | `sz3` | [2, section 5](methodologies/02_prediction-and-entropy-coding.md#5-sz3-interpolation-and-lorenzo) | G, S, M, Pc | P |
| Block transform coding with fixed accuracy (ZFP) | `zfp` | [3, section 1](methodologies/03_transform-coding.md#1-zfp-fixed-accuracy) | G, S, M, Pc | P |
| Wavelet coding with outlier correction (SPERR) | `sperr` | [3, section 2](methodologies/03_transform-coding.md#2-sperr-wavelets-with-outlier-correction) | G, S (2, 3) | P |
| Patch principal components | `patch-pca` | [4, section 1](methodologies/04_patch-dictionaries.md#1-patch-principal-components) | G, S (2) | P |
| Shape-gain vector quantization of patches | `shape-gain-vq` | [4, section 2](methodologies/04_patch-dictionaries.md#2-shape-gain-vector-quantization) | G, S (2) | P |
| Legendre polynomial patch fits | `legendre` | [4, section 3](methodologies/04_patch-dictionaries.md#3-legendre-polynomial-patch-fits) | G, S, M (2) | P |
| Convolutional VQ-VAE tokenizer | `vqvae` | [5, section 1](methodologies/05_learned-tokenizers.md#1-convolutional-vq-vae-tokenizer) | G, S (2) | P |
| Convolutional finite scalar quantization tokenizer | `fsq` | [5, section 2](methodologies/05_learned-tokenizers.md#2-finite-scalar-quantization) | G, S (2) | P |
| Residual finite scalar quantization tokenizer | `rfsq` | [5, section 3](methodologies/05_learned-tokenizers.md#3-residual-fsq) | G, S (2) | P |
| Autoencoder prediction with an error-bounded quantizer | `ae-predictor` | [5, section 4](methodologies/05_learned-tokenizers.md#4-autoencoder-as-a-predictor) | G, S (2) | P |
| Set-field tokenizer | `set-field` | [5, section 5](methodologies/05_learned-tokenizers.md#5-set-field-tokenizer) | G, S, M (2) | P |
| Certified conservative recovery | `certified` | [7](methodologies/07_certified-conservative-recovery.md) | G, S, M, Pc | P, I |
| Certified recovery over Lorenzo coded by regions | `certified-classes` | [7](methodologies/07_certified-conservative-recovery.md), over [2, section 4](methodologies/02_prediction-and-entropy-coding.md#4-residual-coded-by-regions) | G, S, M, Pc | P, I |
| Certified recovery by projection | `certified-projection` | [7, section 8](methodologies/07_certified-conservative-recovery.md#8-without-a-residual-grid-the-projection) | G, S, M, Pc | P, I |
| Least-squares integral projection | `lsq-projection` | [6, section 2](methodologies/06_keeping-regional-integrals.md#2-least-squares-integral-projection) | G, S, M, Pc | I (see the note) |
| Tightened pointwise bound | `tightened-bound` | [6, section 3](methodologies/06_keeping-regional-integrals.md#3-tightened-pointwise-bound) | G, S, M, Pc | P, I |
| Running budget of the region error | `running-budget` | [6, section 4](methodologies/06_keeping-regional-integrals.md#4-running-budget-of-the-regional-error) | G, S, M, Pc | P, I |
| Exact restore of values in regions out of tolerance | `restore` | [6, section 5](methodologies/06_keeping-regional-integrals.md#5-validate-and-restore) | G, S, M, Pc | P, I |
| Certified recovery over SZ3 | `certified-sz3` | [7, section 8](methodologies/07_certified-conservative-recovery.md#8-without-a-residual-grid-the-projection) | G | P, I |
| Certified recovery over SPERR | `certified-sperr` | [7, section 8](methodologies/07_certified-conservative-recovery.md#8-without-a-residual-grid-the-projection) | G, S (2, 3) | P, I |
| Certified recovery over the set-field tokenizer | `certified-set-field` | [7](methodologies/07_certified-conservative-recovery.md) | G, S, M (2) | P, I |
| Bound-targeted tessellation | `tessellation` | [8](methodologies/08_bound-targeted-tessellation.md) | G, S, M (2) | P, C |
| Certified recovery over the tessellation | `tesela` | [8, section 8](methodologies/08_bound-targeted-tessellation.md#8-certified-recovery-over-the-tessellation) | G, S, M (2) | P, I, C |

Note on `lsq-projection`: the method restores the region integrals and gives up the pointwise bound. Its encoder checks the integrals on its own decode, so the evaluation holds the row to them as it does the others that state I.

The matrix also holds ablation rows, which change one component of a method above: `tessellation-fixed-tree`, `tessellation-fixed-levels`, `tessellation-no-bounds`, `tessellation-no-guard`, `tessellation-plain-residual`, `tessellation-no-symbols`, `set-field-classes`, `set-field-p8`, `set-field-p16`, `set-field-p32`, `set-field-l64`, `set-field-l256`, `set-field-l1024`, `certified-beta-fixed`, `certified-anchor-none`, `certified-anchor-means`, `certified-offsets-none`, `certified-smallest-error` and `lorenzo-offsets`. The last two are measured on every case at every bound, the others on six cases at 1e-3.
