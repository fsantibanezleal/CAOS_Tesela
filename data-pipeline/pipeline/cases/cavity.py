"""cavity: the x-component of the velocity in CFDBench's lid-driven cavity problems (Apache-2.0 tag, 64 x 64 grid, float64, one
run per boundary condition, geometry or fluid property, a variable number of time steps). The archive lists the runs by kind and,
within a kind, by parameter, so its last tenth is one corner of the fluid properties in one container under one lid speed. Its 158
runs are 108 flows: density and viscosity vary apart while the velocity depends on their ratio, and runs of one Reynolds number in
containers of one shape are the same field up to a scale. The split therefore takes whole flows at fixed positions within each
kind: of every ten, one for validation and one for test. The 36 held-out fields are shared by the first runs of the test flows."""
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
    split_spec={"policy": "interleaved", "file": "cavity.zip", "every": 10, "val": 2, "test": 7, "note": {
        "en": "CFDBench cavity: whole flows, taken within each kind (boundary conditions, geometries, fluid properties) in the archive's listed order. Runs with the same Reynolds number in a container of the same shape are one flow, the same velocity field up to a scale, and go together; each run that varies the geometry is a flow of its own. Of every ten flows of a kind, the third goes to validation and the eighth to test, so each selection holds the three kinds and a flow is in one selection. 36 held-out fields: three or four per test flow, from its first run, at a constant step that ends at its last time step, never its initial condition.",
        "es": "Cavidad de CFDBench: flujos completos, tomados dentro de cada tipo (condiciones de borde, geometrías, propiedades del fluido) en el orden en que el archivo los lista. Las corridas con el mismo número de Reynolds en un recipiente de la misma forma son un solo flujo, el mismo campo de velocidad salvo una escala, y van juntas; cada corrida que varía la geometría es un flujo propio. De cada diez flujos de un tipo, el tercero va a validación y el octavo a prueba, de modo que cada selección tiene los tres tipos y un flujo está en una sola. 36 campos reservados: tres o cuatro por flujo de prueba, de su primera corrida, a un paso constante que termina en su último paso de tiempo, nunca su condición inicial."}},
)
