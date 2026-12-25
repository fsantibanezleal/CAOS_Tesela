"""swe: the water depth of PDEBench's two-dimensional shallow-water radial dam break (CC BY 4.0, 128 x 128, 1,000 trajectories of
101 time steps). Only the radius of the dam changes from one trajectory to another, and the grid rounds it: the 1,000 trajectories
are 81 different flows, 1 to 38 trajectories each. The split takes whole flows, in the order in which they appear in the file: of
every seven, one for test and one for validation. The 36 held-out fields are three time steps of each of the 12 test flows."""
from __future__ import annotations

from ..datasets.pdebench import PDEBenchReader
from .base import BOUNDS, Case, declared, make_expect

CASE = Case(
    id="swe",
    title={"en": "Shallow water, radial dam break", "es": "Aguas someras, rotura radial de presa"},
    category={"en": "Simulation on a regular grid", "es": "Simulación en malla regular"},
    real_or_synthetic="real",
    dataset_id="pdebench-swe",
    variable="water_depth",
    unit="m",
    domain_kind="grid",
    shape=(128, 128),
    bounds=BOUNDS,
    default_bound="e1e-3",
    methods=declared("grid", criterion=True),
    expect=make_expect(declared("grid", criterion=True)),
    publish="fields",
    reader=PDEBenchReader("trajectories", "data", channel=0),
    split_spec={"policy": "interleaved", "file": "2D_rdb_NA_NA.h5", "every": 7, "val": 5, "test": 3, "note": {
        "en": "PDEBench shallow water, radial dam break: whole flows, in the order in which they appear in the file. Only the radius of the dam changes from one trajectory to another and the grid rounds it, so the 1,000 trajectories of 101 time steps are 81 flows; the trajectories that start from the same field are the same run and go together. Of every seven flows, the fourth goes to test and the sixth to validation: 58 flows in training, 11 in validation, 12 in test. 36 held-out fields: time steps 34, 67 and 100 of the first trajectory of each test flow, never the initial condition.",
        "es": "Aguas someras de PDEBench, rotura radial de presa: flujos completos, en el orden en que aparecen en el archivo. De una trayectoria a otra solo cambia el radio de la presa y la malla lo redondea, de modo que las 1 000 trayectorias de 101 pasos de tiempo son 81 flujos; las trayectorias que parten del mismo campo son la misma corrida y van juntas. De cada siete flujos, el cuarto va a prueba y el sexto a validación: 58 flujos en entrenamiento, 11 en validación, 12 en prueba. 36 campos reservados: los pasos de tiempo 34, 67 y 100 de la primera trayectoria de cada flujo de prueba, nunca la condición inicial."}},
)
