// The references of the documentation pages. Every entry carries a DOI (checked at doi.org: the handle record answers
// responseCode 1) or a URL (checked with an HTTP request that answered 200), both checked on 2026-12-22, and is taken from
// the Sources sections of the research dossiers of the product. The entries added or corrected on 2026-12-25 (quantity of
// interest, shifted quantizers, controlled rounding, coding of the residual, progressive retrieval, predictor and dual
// quantization) were read on that day at their registry record (Crossref, or doi.org for Zenodo) or at their URL. The
// shell reports an entry without a DOI or URL. The technical report of the product stays at its repository until its
// Zenodo DOI exists.
import type { Citation } from '@fasl-work/caos-app-shell';

const arxiv = (n: string) => `https://arxiv.org/abs/${n}`;

export const CITATIONS: Citation[] = [
  // prediction, transforms and error-controlled quantization
  {
    id: 'tao2017',
    label: 'Tao et al. 2017',
    citation:
      'Tao, Di, Chen, Cappello (2017). Significantly improving lossy compression for scientific data sets based on multidimensional prediction and error-controlled quantization. IEEE IPDPS. arXiv:1706.03791.',
    url: arxiv('1706.03791'),
  },
  {
    id: 'liang2022',
    label: 'Liang et al. 2022',
    citation: 'Liang et al. (2022). SZ3: a modular framework for composing prediction-based error-bounded lossy compressors. IEEE Transactions on Big Data. arXiv:2111.02925.',
    url: arxiv('2111.02925'),
  },
  {
    id: 'zhao2021',
    label: 'Zhao et al. 2021',
    citation:
      'Zhao, Di, Dmitriev, Tonellot, Chen, Cappello (2021). Optimizing error-bounded lossy compression for scientific data by dynamic spline interpolation. IEEE ICDE.',
    doi: '10.1109/ICDE51399.2021.00145',
  },
  {
    id: 'lindstrom2014',
    label: 'Lindstrom 2014',
    citation: 'Lindstrom (2014). Fixed-rate compressed floating-point arrays. IEEE Transactions on Visualization and Computer Graphics, 20(12), 2674-2683.',
    doi: '10.1109/TVCG.2014.2346458',
  },
  {
    id: 'li2023',
    label: 'Li, Lindstrom and Clyne 2023',
    citation: 'Li, Lindstrom, Clyne (2023). Lossy scientific data compression with SPERR. IEEE IPDPS, 1007-1017.',
    doi: '10.1109/IPDPS54959.2023.00104',
  },
  {
    id: 'said1996',
    label: 'Said and Pearlman 1996',
    citation:
      'Said, Pearlman (1996). A new, fast, and efficient image codec based on set partitioning in hierarchical trees. IEEE Transactions on Circuits and Systems for Video Technology, 6(3), 243-250.',
    doi: '10.1109/76.499834',
  },
  {
    id: 'ainsworth2019',
    label: 'Ainsworth et al. 2019',
    citation:
      'Ainsworth, Tugluk, Whitney, Klasky (2019). Multilevel techniques for compression and reduction of scientific data: quantitative control of accuracy in derived quantities. SIAM Journal on Scientific Computing, 41(4), A2146-A2171.',
    doi: '10.1137/18M1208885',
  },
  {
    id: 'ibarria2003',
    label: 'Ibarria et al. 2003',
    citation:
      'Ibarria, Lindstrom, Rossignac, Szymczak (2003). Out-of-core compression and decompression of large n-dimensional scalar fields. Computer Graphics Forum, 22(3), 343-348.',
    doi: '10.1111/1467-8659.00681',
  },
  {
    id: 'tian2020',
    label: 'Tian et al. 2020',
    citation: 'Tian et al. (2020). cuSZ: an efficient GPU-based error-bounded lossy compression framework for scientific data. PACT 2020.',
    doi: '10.1145/3410463.3414624',
  },
  {
    id: 'ballester2020',
    label: 'Ballester-Ripoll, Lindstrom and Pajarola 2020',
    citation: 'Ballester-Ripoll, Lindstrom, Pajarola (2020). TTHRESH: tensor compression for multidimensional visual data. IEEE TVCG, 26(9). arXiv:1806.05952.',
    url: arxiv('1806.05952'),
  },
  // vector quantization and rate-distortion optimisation
  {
    id: 'gray1984',
    label: 'Gray 1984',
    citation: 'Gray (1984). Vector quantization. IEEE ASSP Magazine, April 1984.',
    url: 'https://www.ee.columbia.edu/~dpwe/papers/Gray84-vq.pdf',
  },
  {
    id: 'sullivan1998',
    label: 'Sullivan and Wiegand 1998',
    citation: 'Sullivan, Wiegand (1998). Rate-distortion optimization for video compression. IEEE Signal Processing Magazine, 15(6), 74-90.',
    doi: '10.1109/79.733497',
  },
  {
    id: 'burstedde2011',
    label: 'Burstedde, Wilcox and Ghattas 2011',
    citation: 'Burstedde, Wilcox, Ghattas (2011). p4est: scalable algorithms for parallel adaptive mesh refinement on forests of octrees. SIAM Journal on Scientific Computing, 33(3), 1103-1133.',
    doi: '10.1137/100791634',
  },
  {
    id: 'cavoretto2016',
    label: 'Cavoretto et al. 2016',
    citation: 'Cavoretto, De Marchi, De Rossi, Perracchione, Santin (2016). Partition of unity interpolation using stable kernel-based techniques. arXiv:1607.03278.',
    url: arxiv('1607.03278'),
  },
  // learned tokenizers and neural fields
  {
    id: 'vandenoord2017',
    label: 'van den Oord, Vinyals and Kavukcuoglu 2017',
    citation: 'van den Oord, Vinyals, Kavukcuoglu (2017). Neural discrete representation learning. NeurIPS. arXiv:1711.00937.',
    url: arxiv('1711.00937'),
  },
  {
    id: 'lancucki2020',
    label: 'Lancucki, Chorowski and Sanchez 2020',
    citation: 'Lancucki, Chorowski, Sanchez et al. (2020). Robust training of vector quantized bottleneck models. arXiv:2005.08520.',
    url: arxiv('2005.08520'),
  },
  {
    id: 'zeghidour2021',
    label: 'Zeghidour et al. 2021',
    citation: 'Zeghidour et al. (2021). SoundStream: an end-to-end neural audio codec. arXiv:2107.03312.',
    url: arxiv('2107.03312'),
  },
  {
    id: 'lee2022rq',
    label: 'Lee et al. 2022 (residual quantization)',
    citation: 'Lee et al. (2022). Autoregressive image generation using residual quantization (RQ-VAE). arXiv:2203.01941.',
    url: arxiv('2203.01941'),
  },
  {
    id: 'mentzer2023',
    label: 'Mentzer et al. 2023',
    citation: 'Mentzer, Minnen, Agustsson, Tschannen (2023). Finite scalar quantization: VQ-VAE made simple. arXiv:2309.15505.',
    url: arxiv('2309.15505'),
  },
  {
    id: 'liu2021',
    label: 'Liu et al. 2021',
    citation: 'Liu, Di, Zhao, Jin, Tao, Liang, Chen, Cappello (2021). Exploring autoencoder-based error-bounded compression for scientific data (AE-SZ). IEEE CLUSTER. arXiv:2105.11730.',
    url: arxiv('2105.11730'),
  },
  {
    id: 'tancik2020',
    label: 'Tancik et al. 2020',
    citation: 'Tancik et al. (2020). Fourier features let networks learn high frequency functions in low dimensional domains. NeurIPS. arXiv:2006.10739.',
    url: arxiv('2006.10739'),
  },
  {
    id: 'sitzmann2020',
    label: 'Sitzmann et al. 2020',
    citation: 'Sitzmann, Martel, Bergman, Lindell, Wetzstein (2020). Implicit neural representations with periodic activation functions. NeurIPS. arXiv:2006.09661.',
    url: arxiv('2006.09661'),
  },
  {
    id: 'perez2018',
    label: 'Perez et al. 2018',
    citation: 'Perez, Strub, de Vries, Dumoulin, Courville (2018). FiLM: visual reasoning with a general conditioning layer. AAAI. arXiv:1709.07871.',
    url: arxiv('1709.07871'),
  },
  {
    id: 'bamler2022',
    label: 'Bamler 2022',
    citation: 'Bamler (2022). Understanding entropy coding with asymmetric numeral systems (ANS): a statistician\'s perspective. arXiv:2201.01741.',
    url: arxiv('2201.01741'),
  },
  // constraints, certification and derived quantities
  {
    id: 'hansen2023',
    label: 'Hansen et al. 2023',
    citation: 'Hansen, Maddix, Alizadeh, Gupta, Mahoney (2023). Learning physical models that can respect conservation laws (ProbConserv). ICML. arXiv:2302.11002.',
    url: arxiv('2302.11002'),
  },
  {
    id: 'jiao2022',
    label: 'Jiao et al. 2022',
    citation: 'Jiao, Di, Guo, Zhao et al. (2022). Toward quantity-of-interest preserving lossy compression for scientific data. PVLDB, 16(4), 697-710.',
    doi: '10.14778/3574245.3574255',
  },
  {
    id: 'liu2025',
    label: 'Liu et al. 2025',
    citation:
      'Liu, Jiao, Zhao, Liang, Di, Cappello (2025). QPET: a versatile and portable quantity-of-interest-preservation framework for error-bounded lossy compression. PVLDB, 18(8), 2440-2453. arXiv:2412.02799.',
    doi: '10.14778/3742728.3742739',
  },
  // shifted quantizers and controlled rounding
  {
    id: 'chen2001',
    label: 'Chen and Wornell 2001',
    citation:
      'Chen, Wornell (2001). Quantization index modulation: a class of provably good methods for digital watermarking and information embedding. IEEE Transactions on Information Theory, 47(4), 1423.',
    url: 'https://dsp-group.mit.edu/wp-content/uploads/2024/11/QuantizationIndexMod.pdf',
  },
  {
    id: 'bist2000',
    label: 'Bist 2000',
    citation: 'Bist (2000). Adaptive entropy coding in adaptive quantization framework for video signal coding systems and processes. US patent 6118822.',
    url: 'https://patents.google.com/patent/US6118822/en',
  },
  {
    id: 'cont2014',
    label: 'Cont and Heidari 2014',
    citation: 'Cont, Heidari (2014). Optimal rounding under integer constraints. arXiv:1501.00014.',
    url: arxiv('1501.00014'),
  },
  {
    id: 'doerr2006',
    label: 'Doerr et al. 2006',
    citation: 'Doerr, Friedrich, Klein, Osbild (2006). Unbiased matrix rounding. arXiv:cs/0604068.',
    url: arxiv('cs/0604068'),
  },
  {
    id: 'cox1987',
    label: 'Cox et al. 1987',
    citation:
      'Cox, Fagan, Greenberg, Hemmig (1987). Research at the Census Bureau into disclosure avoidance technique for tabular data. US Census Bureau, SRD Research Report Census/SRD/RR-87/06.',
    url: 'https://www.census.gov/content/dam/Census/library/working-papers/1987/adrm/rr87-06.pdf',
  },
  {
    id: 'benedetto2006',
    label: 'Benedetto, Powell and Yilmaz 2006',
    citation: 'Benedetto, Powell, Yilmaz (2006). Sigma-delta quantization and finite frames. IEEE Transactions on Information Theory, 52(5).',
    url: 'https://personal.math.ubc.ca/~oyilmaz/preprints/ffsd_BPY1.pdf',
  },
  {
    id: 'lipshitz1992',
    label: 'Lipshitz, Wannamaker and Vanderkooy 1992',
    citation: 'Lipshitz, Wannamaker, Vanderkooy (1992). Quantization and dither: a theoretical survey. Journal of the Audio Engineering Society, 40(5), 355.',
    url: 'https://hajim.rochester.edu/ece/sites/zduan/teaching/ece472/reading/Lipshitz_1992.pdf',
  },
  // coding of the residual
  {
    id: 'matsuda2005',
    label: 'Matsuda et al. 2005',
    citation: 'Matsuda, Ozaki, Umezu, Itoh (2005). Lossless coding using variable block-size adaptive prediction optimized for each image. EUSIPCO 2005.',
    doi: '10.5281/zenodo.38993',
  },
  {
    id: 'chou1989',
    label: 'Chou, Lookabaugh and Gray 1989 (pruning)',
    citation:
      'Chou, Lookabaugh, Gray (1989). Optimal pruning with applications to tree-structured source coding and modeling. IEEE Transactions on Information Theory, 35(2), 299-315.',
    doi: '10.1109/18.32124',
  },
  {
    id: 'chou1989ecvq',
    label: 'Chou, Lookabaugh and Gray 1989 (entropy-constrained VQ)',
    citation: 'Chou, Lookabaugh, Gray (1989). Entropy-constrained vector quantization. IEEE Transactions on Acoustics, Speech, and Signal Processing, 37(1), 31-42.',
    doi: '10.1109/29.17498',
  },
  {
    id: 'jian2024',
    label: 'Jian et al. 2024',
    citation: 'Jian et al. (2024). CliZ: optimizing lossy compression for climate datasets with adaptive fine-tuned data prediction. IEEE IPDPS, 417-429.',
    doi: '10.1109/IPDPS57955.2024.00044',
  },
  {
    id: 'zhu2026',
    label: 'Zhu, Ranka and Rangarajan 2026',
    citation: 'Zhu, Ranka, Rangarajan (2026). Residual modeling for high-fidelity learned compression of scientific data. arXiv:2606.05389.',
    url: arxiv('2606.05389'),
  },
  // progressive retrieval under an error bound
  {
    id: 'liang2021',
    label: 'Liang et al. 2021',
    citation: 'Liang et al. (2021). Error-controlled, progressive, and adaptable retrieval of scientific data with multilevel decomposition. SC21, 1-13.',
    doi: '10.1145/3458817.3476179',
  },
  {
    id: 'magri2023',
    label: 'Magri and Lindstrom 2023',
    citation: 'Magri, Lindstrom (2023). A general framework for progressive data compression and retrieval. IEEE Transactions on Visualization and Computer Graphics. arXiv:2308.11759.',
    doi: '10.1109/TVCG.2023.3327186',
  },
  {
    id: 'yang2025',
    label: 'Yang et al. 2025',
    citation: 'Yang et al. (2025). IPComp: interpolation based progressive lossy compression for scientific applications. HPDC 2025, 1-14.',
    doi: '10.1145/3731545.3731578',
  },
  {
    id: 'lee2022qoi',
    label: 'Lee et al. 2022',
    citation:
      'Lee, Gong, Choi, Banerjee, Klasky, Ranka, Rangarajan (2022). Error-bounded learned scientific data compression with preservation of derived quantities. Applied Sciences, 12(13), 6718.',
    doi: '10.3390/app12136718',
  },
  {
    id: 'zhang2010',
    label: 'Zhang and Shu 2010',
    citation: 'Zhang, Shu (2010). On maximum-principle-satisfying high order schemes for scalar conservation laws. Journal of Computational Physics, 229, 3091-3120.',
    doi: '10.1016/j.jcp.2009.12.030',
  },
  {
    id: 'angelopoulos2021',
    label: 'Angelopoulos and Bates 2021',
    citation: 'Angelopoulos, Bates (2021). A gentle introduction to conformal prediction and distribution-free uncertainty quantification. arXiv:2107.07511.',
    url: arxiv('2107.07511'),
  },
  // statistics and requirements
  {
    id: 'wilcoxon1945',
    label: 'Wilcoxon 1945',
    citation: 'Wilcoxon (1945). Individual comparisons by ranking methods. Biometrics Bulletin, 1(6), 80-83.',
    doi: '10.2307/3001968',
  },
  {
    id: 'cappello2025',
    label: 'Cappello et al. 2025',
    citation: 'Cappello et al. (2025). Lossy compression of scientific data: applications constrains and requirements. arXiv:2503.20031.',
    url: arxiv('2503.20031'),
  },
  {
    id: 'baker2016',
    label: 'Baker et al. 2016',
    citation: 'Baker et al. (2016). Evaluating lossy data compression on climate simulation data within a large ensemble. Geoscientific Model Development, 9, 4381-4403.',
    doi: '10.5194/gmd-9-4381-2016',
  },
  // datasets
  {
    id: 'ohana2024',
    label: 'Ohana et al. 2024',
    citation: 'Ohana et al. (2024). The Well: a large-scale collection of diverse physics simulations for machine learning. NeurIPS Datasets and Benchmarks. arXiv:2412.00568.',
    url: arxiv('2412.00568'),
  },
  {
    id: 'thewelltrl2d',
    label: 'The Well, turbulent_radiative_layer_2D',
    citation: 'Polymathic AI. The Well: turbulent_radiative_layer_2D, dataset page.',
    url: 'https://polymathic-ai.org/the_well/datasets/turbulent_radiative_layer_2D/',
  },
  {
    id: 'fielding2020',
    label: 'Fielding et al. 2020',
    citation: 'Fielding, D. B., Ostriker, E. C., Bryan, G. L. and Jermyn, A. S. (2020). Multiphase gas and the fractal nature of radiative turbulent mixing layers. The Astrophysical Journal Letters, 894(2), L24. arXiv:2003.08390.',
    doi: '10.3847/2041-8213/ab8d2c',
  },
  {
    id: 'takamoto2022',
    label: 'Takamoto et al. 2022',
    citation: 'Takamoto et al. (2022). PDEBench: an extensive benchmark for scientific machine learning. NeurIPS Datasets and Benchmarks. arXiv:2210.07182.',
    url: arxiv('2210.07182'),
  },
  {
    id: 'luo2023',
    label: 'Luo et al. 2023',
    citation: 'Luo et al. (2023). CFDBench: a large-scale benchmark for machine learning methods in fluid dynamics. arXiv:2310.05963.',
    url: arxiv('2310.05963'),
  },
  {
    id: 'bonnet2022',
    label: 'Bonnet et al. 2022',
    citation: 'Bonnet et al. (2022). AirfRANS: high fidelity computational fluid dynamics dataset for approximating Reynolds-averaged Navier-Stokes solutions. NeurIPS Datasets and Benchmarks. arXiv:2212.07564.',
    url: arxiv('2212.07564'),
  },
  {
    id: 'zhao2020',
    label: 'Zhao et al. 2020',
    citation: 'Zhao et al. (2020). SDRBench: scientific data reduction benchmark for lossy compressors. arXiv:2101.03201.',
    url: arxiv('2101.03201'),
  },
  {
    id: 'weatherbench2',
    label: 'WeatherBench 2',
    citation: 'WeatherBench 2: data guide (ERA5 per-variable stores, 6-hourly, 1959 to 2023).',
    url: 'https://weatherbench2.readthedocs.io/en/latest/data-guide.html',
  },
  {
    id: 'odbl',
    label: 'ODbL v1.0',
    citation: 'Open Data Commons Open Database License (ODbL) 1.0.',
    url: 'https://opendatacommons.org/licenses/odbl/1-0/',
  },
  {
    id: 'copernicus',
    label: 'Copernicus licence',
    citation: 'Licence to use Copernicus products.',
    url: 'https://cds.climate.copernicus.eu/licences/licence-to-use-copernicus-products',
  },
  {
    id: 'darus2022',
    label: 'PDEBench datasets (DaRUS)',
    citation: 'PDEBench Datasets (2022). DaRUS, University of Stuttgart. doi:10.18419/darus-2986. CC BY 4.0.',
    doi: '10.18419/darus-2986',
  },
  {
    id: 'hersbach2020',
    label: 'Hersbach et al. 2020',
    citation: 'Hersbach et al. (2020). The ERA5 global reanalysis. Quarterly Journal of the Royal Meteorological Society, 146, 1999-2049.',
    doi: '10.1002/qj.3803',
  },
  {
    id: 'rasp2024',
    label: 'Rasp et al. 2024',
    citation:
      'Rasp, Hoyer, Merose, Langmore, Battaglia, Russell, et al. (2024). WeatherBench 2: a benchmark for the next generation of data-driven global weather models. Journal of Advances in Modeling Earth Systems, 16, e2023MS004019.',
    doi: '10.1029/2023MS004019',
  },
  {
    id: 'ecmwfera5',
    label: 'ERA5 data documentation',
    citation: 'ECMWF. ERA5: data documentation (parameter listing: 2 metre temperature, short name 2t, parameter id 167, K).',
    url: 'https://confluence.ecmwf.int/display/CKB/ERA5%3A+data+documentation',
  },
  {
    id: 'almgren2013',
    label: 'Almgren et al. 2013',
    citation: 'Almgren, Bell, Lijewski, Lukic, Van Andel (2013). Nyx: a massively parallel AMR code for computational cosmology. arXiv:1301.4498.',
    url: arxiv('1301.4498'),
  },
  {
    id: 'cabot2006',
    label: 'Cabot and Cook 2006',
    citation: 'Cabot, Cook (2006). Reynolds number effects on Rayleigh-Taylor instability with possible implications for type Ia supernovae. Nature Physics, 2, 562-568.',
    doi: '10.1038/nphys361',
  },
  {
    id: 'skamarock2008',
    label: 'Skamarock et al. 2008',
    citation: 'Skamarock, Klemp, Dudhia, Gill, Barker, Duda, et al. (2008). A description of the Advanced Research WRF version 3. NCAR Technical Note NCAR/TN-475+STR.',
    doi: '10.5065/D68S4MVH',
  },
  {
    id: 'vis2004',
    label: 'IEEE Visualization 2004 contest',
    citation: 'IEEE Visualization 2004 Contest: data set (Hurricane Isabel, NCAR WRF simulation; 500 x 500 x 100, 48 time steps).',
    url: 'http://vis.computer.org/vis2004contest/data.html',
  },
  // the product's own definitions
  {
    id: 'tesela-report',
    label: { en: 'Tesela technical report', es: 'Informe técnico de Tesela' },
    citation: 'Technical report of this product: the definitions of the certified conservative recovery, the mean-anchored base and the bound-targeted tessellation, as the engine runs them. Hosted at the product repository until its Zenodo DOI exists.',
    url: 'https://github.com/fsantibanezleal/CAOS_Tesela',
  },
];
