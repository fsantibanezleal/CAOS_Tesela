"""cavity: the x-component of the velocity in CFDBench's lid-driven cavity problems (Apache-2.0 tag, 64 x 64 grid, float64, one
run per boundary condition, geometry or fluid property, a variable number of time steps). The archive lists the runs by kind and,
within a kind, by parameter, so its last tenth is one corner of the fluid properties in one container under one lid speed. The
split therefore takes whole runs at fixed positions within each kind: of every ten, one for validation and one for test. The 36
held-out fields are shared by the test runs."""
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
        "en": "CFDBench cavity: whole runs, taken within each kind (boundary conditions, geometries, fluid properties) in the archive's listed order. Of every ten runs of a kind, the third goes to validation and the eighth to test, so each selection holds the three kinds and a run is in one selection. 36 held-out fields: two or three per test run, at a constant step that ends at its last time step, never its initial condition.",
        "es": "Cavidad de CFDBench: corridas completas, tomadas dentro de cada tipo (condiciones de borde, geometrías, propiedades del fluido) en el orden en que el archivo las lista. De cada diez corridas de un tipo, la tercera va a validación y la octava a prueba, de modo que cada selección tiene los tres tipos y una corrida está en una sola. 36 campos reservados: dos o tres por corrida de prueba, a un paso constante que termina en su último paso de tiempo, nunca su condición inicial."}},
)
