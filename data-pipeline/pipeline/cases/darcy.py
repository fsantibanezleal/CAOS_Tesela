"""darcy: the pressure of PDEBench's two-dimensional Darcy flow, beta 1.0 (CC BY 4.0, 128 x 128, 10,000 independent draws of
the random permeability). The split is 80/10/10 of the draws in file order; 36 held-out fields are chosen by a step over the
test draws."""
from __future__ import annotations

from ..datasets.pdebench import PDEBenchReader
from .base import BOUNDS, Case, declared, make_expect

CASE = Case(
    id="darcy",
    title={"en": "Darcy flow, 2D", "es": "Flujo de Darcy, 2D"},
    category={"en": "Simulation on a regular grid", "es": "Simulación en malla regular"},
    real_or_synthetic="real",
    dataset_id="pdebench-darcy",
    variable="pressure",
    unit="dimensionless",
    domain_kind="grid",
    shape=(128, 128),
    bounds=BOUNDS,
    default_bound="e1e-3",
    methods=declared("grid", criterion=True),
    expect=make_expect(declared("grid", criterion=True)),
    publish="fields",
    reader=PDEBenchReader("flat", "tensor"),
    split_spec={"policy": "contiguous", "file": "2D_DarcyFlow_beta1.0_Train.hdf5", "note": {
        "en": "PDEBench Darcy flow, beta 1.0: 10,000 independent draws of the random permeability, 80/10/10 in file order. 36 held-out fields: a constant step over the test draws.",
        "es": "Flujo de Darcy de PDEBench, beta 1.0: 10 000 realizaciones independientes de la permeabilidad aleatoria, 80/10/10 en el orden del archivo. 36 campos reservados: un paso constante sobre las realizaciones de prueba."}},
)
