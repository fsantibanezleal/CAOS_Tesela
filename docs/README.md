# Docs, the Tesela wiki

Tesela measures how well error-bounded descriptions of physical fields keep their pointwise bound and their region
integrals, and it proposes two methods of its own: a certified recovery that keeps both, and a tessellation whose
patches are chosen for the bound. The pipeline, its validation and these documents are the product;
the web application is the workbench that shows the results. The requirements and their gates are in
[the design document](design/SDD.md).

## Map

- [architecture.md](architecture.md): how the repository works, from the data to the browser.
- [methodologies.md](methodologies.md): the theory of the problem, the methods, their equations and the measures.
- [cases.md](cases.md): the ten cases, their domains and how each is measured.
- [frameworks.md](frameworks.md): one card per engine and library, with what it is for and how it is installed.
- [guides.md](guides.md): how to run the pipeline, add data, use the graphics card, run the API and write the notebooks.
- [design/SDD.md](design/SDD.md): the software design document; [design/measured-resources.md](design/measured-resources.md)
  holds the measured resources.

## Where the numbers come from

No page of this wiki states a measured rate, error, ranking or time of a method. Those values are computed by the pipeline
into `data/derived/matrix.json` with their intervals and tests, and the Benchmark page reads them from there
([chapter 06](architecture/06_model-evaluation.md)). Every dataset is a public scientific dataset, simulation or
reanalysis, and every page that concerns a case names its source.

## Data policy

The raw datasets are never committed. They live under the data root (`CAOS_DATA_ROOT`) with the field records, descriptions
and result records, and the fitted weights live under the models root (`CAOS_MODELS_ROOT`). The repository commits the
source and split manifests, the checkpoint manifests and the exported documents under `data/derived/` (the layout is in
`data/README.md`). What the web publishes follows the licence of each source:

| Source of the cases | Licence | Published |
|---|---|---|
| The Well (`trl2d`), PDEBench (`darcy`, `swe`, `diffreact`) | CC BY 4.0 | case bundles |
| CFDBench (`cavity`) | Apache-2.0 tag | case bundles |
| WeatherBench 2 ERA5 (`era5`) | Copernicus licence | case bundles |
| AirfRANS (`airfrans`) | ODbL 1.0 | case bundles, with the licence notice |
| SDRBench Nyx, Miranda and Hurricane ISABEL (`nyx`, `miranda`, `isabel`) | no licence stated | metrics only |

A case published as metrics only has its statistics and method results in the matrix and no field, bundle or recovery
fixture. Weights trained on a dataset carry the licence of that dataset.
