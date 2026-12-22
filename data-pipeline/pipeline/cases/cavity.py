"""cavity: the x-component of the velocity in CFDBench's lid-driven cavity problems (Apache-2.0 tag, 64 x 64 grid, float64, one
case per boundary condition, geometry or fluid property, a variable number of time steps). The split is 80/10/10 by case in the
archive's listed order (boundary-condition cases first, fluid-property cases last); 36 held-out fields are chosen by a step over
the test samples."""
from __future__ import annotations

from ..datasets.cfdbench import CFDBenchReader
from .base import BOUNDS, Case, declared, make_expect

CASE = Case(
    id="cavity",
    title={"en": "Lid-driven cavity flow", "es": "Flujo en cavidad con tapa deslizante"},
    category={"en": "Simulation on a regular grid", "es": "Simulación en malla regular"},
    real_or_synthetic="real",
    dataset_id="cfdbench-cavity",
    variable="u",
    unit="m/s",
    domain_kind="grid",
    shape=(64, 64),
    bounds=BOUNDS,
    default_bound="e1e-3",
    methods=declared("grid", criterion=True),
    expect=make_expect(declared("grid", criterion=True), 64.0),
    publish="fields",
    max_bpv=64.0,
    reader=CFDBenchReader("u"),
    split_spec={"policy": "contiguous", "file": "cavity.zip", "note": {
        "en": "CFDBench cavity: the cases in the archive's listed order (boundary conditions, geometries, fluid properties), then the time steps of each case; 80/10/10 by case, so a case is in one split. 36 held-out fields: a constant step over the test samples.",
        "es": "Cavidad de CFDBench: los casos en el orden en que el archivo los lista (condiciones de borde, geometrías, propiedades del fluido) y luego los pasos de tiempo de cada caso; 80/10/10 por caso, de modo que un caso está en una partición. 36 campos reservados: un paso constante sobre las muestras de prueba."}},
)
