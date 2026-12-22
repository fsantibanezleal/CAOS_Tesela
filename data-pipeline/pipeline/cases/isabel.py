"""isabel: pressure of the Hurricane ISABEL simulation at time step 48 (SDRBench, no licence stated, 100x500x500 grid, float32). The volume is cut into blocks of 100x125x125, numbered in C
order of the block grid; the split is spatial, the blocks either side of the mid plane of axis 1 (the lower half train and
validation, the upper half test; validation is the last 10% of the lower blocks, at least one). Every test block is evaluated.
The case publishes metrics only: the dataset states no licence for redistributing its fields."""
from __future__ import annotations

from ..datasets.sdrbench import SDRBenchReader
from .base import BOUNDS, Case, SDRBENCH_REASON, declared, make_expect

CASE = Case(
    id="isabel",
    title={"en": "Hurricane ISABEL pressure", "es": "Presión del huracán ISABEL"},
    category={"en": "Volume from a simulation", "es": "Volumen de una simulación"},
    real_or_synthetic="real",
    dataset_id="sdrbench-isabel",
    variable="pressure",
    unit="Pa",
    domain_kind="grid",
    shape=(100, 125, 125),
    bounds=BOUNDS,
    default_bound="e1e-3",
    methods=declared("grid"),
    expect=make_expect(declared("grid")),
    publish="metrics-only",
    publish_reason=SDRBENCH_REASON,
    reader=SDRBenchReader((100, 500, 500), (100, 125, 125), "<f4", "pressure"),
    baseline_tokenizer=False,
    max_bpv=32.0,
    split_spec={"policy": "spatial", "file": "100x500x500/Pf48.bin.f32", "axis": 1, "evaluate": "all", "note": {
        "en": "SDRBench Hurricane ISABEL: the 100x500x500 volume cut into blocks of 100x125x125; spatial split at the mid plane of axis 1: the lower blocks train and validation (validation: the last 10%, at least one block), the upper blocks test. Every test block is evaluated. Metrics only: the dataset states no licence for field copies.",
        "es": "SDRBench Hurricane ISABEL: el volumen de 100x500x500 cortado en bloques de 100x125x125; partición espacial en el plano medio del eje 1: los bloques inferiores son entrenamiento y validación (validación: el último 10%, al menos un bloque), los superiores son prueba. Se evalúa cada bloque de prueba. Solo métricas: el conjunto no declara licencia para copias de los campos."}},
)
