"""miranda: density of the Miranda turbulence simulation (SDRBench, no licence stated, 256x384x384 grid, float64). The volume is cut into blocks of 128x128x128, numbered in C
order of the block grid; the split is spatial, the blocks either side of the mid plane of axis 0 (the lower half train and
validation, the upper half test; validation is the last 10% of the lower blocks, at least one). Every test block is evaluated.
The case publishes metrics only: the dataset states no licence for redistributing its fields."""
from __future__ import annotations

from ..datasets.sdrbench import SDRBenchReader
from .base import BOUNDS, Case, SDRBENCH_REASON, declared, make_expect

CASE = Case(
    id="miranda",
    title={"en": "Miranda density", "es": "Densidad de Miranda"},
    category={"en": "Volume from a simulation", "es": "Volumen de una simulación"},
    real_or_synthetic="real",
    dataset_id="sdrbench-miranda",
    variable="density",
    unit="dimensionless",
    domain_kind="grid",
    shape=(128, 128, 128),
    bounds=BOUNDS,
    default_bound="e1e-3",
    methods=declared("grid"),
    expect=make_expect(declared("grid"), 64.0),
    publish="metrics-only",
    publish_reason=SDRBENCH_REASON,
    reader=SDRBenchReader((256, 384, 384), (128, 128, 128), "<f8", "density"),
    baseline_tokenizer=False,
    max_bpv=64.0,
    split_spec={"policy": "spatial", "file": "256x384x384/density.d64", "axis": 0, "evaluate": "all", "note": {
        "en": "SDRBench Miranda: the 256x384x384 volume cut into blocks of 128x128x128; spatial split at the mid plane of axis 0: the lower blocks train and validation (validation: the last 10%, at least one block), the upper blocks test. Every test block is evaluated. Metrics only: the dataset states no licence for field copies.",
        "es": "SDRBench Miranda: el volumen de 256x384x384 cortado en bloques de 128x128x128; partición espacial en el plano medio del eje 0: los bloques inferiores son entrenamiento y validación (validación: el último 10%, al menos un bloque), los superiores son prueba. Se evalúa cada bloque de prueba. Solo métricas: el conjunto no declara licencia para copias de los campos."}},
)
