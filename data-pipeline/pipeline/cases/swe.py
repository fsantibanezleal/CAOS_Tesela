"""swe: the water depth of PDEBench's two-dimensional shallow-water radial dam break (CC BY 4.0, 128 x 128, 1,000 trajectories of
101 time steps). The split is 80/10/10 by trajectory in file order, every time step of a trajectory in one split; 36 held-out
fields are chosen by a step over the test samples."""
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
    split_spec={"policy": "contiguous", "file": "2D_rdb_NA_NA.h5", "note": {
        "en": "PDEBench shallow water, radial dam break: 1,000 trajectories of 101 time steps, 80/10/10 by trajectory in file order (every time step of a trajectory is in one split). 36 held-out fields: a constant step over the test samples.",
        "es": "Aguas someras de PDEBench, rotura radial de presa: 1 000 trayectorias de 101 pasos de tiempo, 80/10/10 por trayectoria en el orden del archivo (todos los pasos de una trayectoria están en una partición). 36 campos reservados: un paso constante sobre las muestras de prueba."}},
)
