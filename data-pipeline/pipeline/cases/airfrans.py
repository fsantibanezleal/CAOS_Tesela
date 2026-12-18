"""airfrans: the pressure at the nodes of the internal meshes of AirfRANS (ODbL 1.0, Reynolds-averaged flows around airfoils, a mesh
of its own per simulation). The domain is a triangle mesh per sample whose weights are the lumped nodal areas. The split is the
official ``full`` task: its train list (the last 10% of it for validation) and its test list; 36 held-out fields are chosen by
a step over the test simulations. The Lorenzo predictor is defined on regular grids, so the meshes are measured with the three
conserving methods."""
from __future__ import annotations

from ..datasets.airfrans import AirfRANSReader
from .base import BOUNDS, NO_PREDICTOR, Case, make_expect

CASE = Case(
    id="airfrans",
    title={"en": "Flow around an airfoil", "es": "Flujo alrededor de un perfil"},
    category={"en": "Simulation on an unstructured mesh", "es": "Simulación en malla no estructurada"},
    real_or_synthetic="real",
    dataset_id="airfrans",
    variable="pressure",
    unit="m2/s2",
    domain_kind="mesh2d",
    shape=(),
    bounds=BOUNDS,
    default_bound="e1e-3",
    methods=NO_PREDICTOR,
    expect=make_expect(NO_PREDICTOR),
    publish="fields",
    reader=AirfRANSReader("p"),
    weights="lumped-area",
    per_sample=True,
    baseline_tokenizer=False,
    split_spec={"policy": "official", "file": "Dataset.zip", "val_share": 0.1, "note": {
        "en": "AirfRANS official full task: the train list (its last 10% for validation) then the test list, in the order of the dataset's manifest. 36 held-out simulations: a constant step over the test list.",
        "es": "Tarea full oficial de AirfRANS: la lista de entrenamiento (su último 10% para validación) y luego la de prueba, en el orden del manifiesto del conjunto. 36 simulaciones reservadas: un paso constante sobre la lista de prueba."}},
)
