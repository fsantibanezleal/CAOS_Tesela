"""diffreact: the activator of PDEBench's two-dimensional diffusion-reaction system (CC BY 4.0, 128 x 128, 1,000 trajectories of 101
time steps, activator and inhibitor as channels 0 and 1). The split is 80/10/10 by trajectory in file order; 36 held-out
fields are chosen by a step over the test samples."""
from __future__ import annotations

from ..datasets.pdebench import PDEBenchReader
from .base import BOUNDS, Case, declared, make_expect

CASE = Case(
    id="diffreact",
    title={"en": "Diffusion-reaction, 2D", "es": "Difusión-reacción, 2D"},
    category={"en": "Simulation on a regular grid", "es": "Simulación en malla regular"},
    real_or_synthetic="real",
    dataset_id="pdebench-diffreact",
    variable="activator",
    unit="dimensionless",
    domain_kind="grid",
    shape=(128, 128),
    bounds=BOUNDS,
    default_bound="e1e-3",
    methods=declared("grid", criterion=True),
    expect=make_expect(declared("grid", criterion=True)),
    publish="fields",
    reader=PDEBenchReader("trajectories", "data", channel=0),
    split_spec={"policy": "contiguous", "file": "2D_diff-react_NA_NA.h5", "note": {
        "en": "PDEBench diffusion-reaction: 1,000 trajectories of 101 time steps, 80/10/10 by trajectory in file order. 36 held-out activator fields: a constant step over the test samples.",
        "es": "Difusión-reacción de PDEBench: 1 000 trayectorias de 101 pasos de tiempo, 80/10/10 por trayectoria en el orden del archivo. 36 campos de activador reservados: un paso constante sobre las muestras de prueba."}},
)
