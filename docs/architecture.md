# Architecture

How Tesela works, from public datasets to a view in the browser.

- [01, overview](architecture/01_overview.md): the lanes, what runs in each, and the path from committed artifacts to a view
- [02, determinism and the trace](architecture/02_determinism-and-trace.md): seeds, hashes, engine versions and what a rerun reproduces
- [03, the lane gate](architecture/03_the-gate.md): what decides whether a computation may run live
- [04, the live lane](architecture/04_live-lane.md): the recovery in the browser
- [05, the precompute pipeline](architecture/05_precompute-pipeline.md): the stages, the commands and what each writes
- [06, model evaluation](architecture/06_model-evaluation.md): the method matrix, intervals, tests and declared criteria
- [07, deploy](architecture/07_deploy.md): what is published and how it is checked
- [08, data contracts](architecture/08_data-contracts.md): producers, contracts, consumers, versions and missing data

The binding decisions of the architecture are ADR-0057 (the archetype), ADR-0058 (the architecture modal), ADR-0069
(scientific completeness), ADR-0071 (the interface floor), ADR-0074 (the continuous integration budget), ADR-0075 (the
software design document) and ADR-0078 (rules live in the base), in the CAOS conventions. The requirements of the product
and their gates are in [the design document](design/SDD.md).
