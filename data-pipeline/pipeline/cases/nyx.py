"""nyx: baryon density of the Nyx cosmological simulation (SDRBench, no licence stated, 512x512x512 grid, float32). The volume is cut into blocks of 128x128x128, numbered in C
order of the block grid; the split is spatial, the blocks either side of the mid plane of axis 0 (the lower half train and
validation, the upper half test; validation is the last 10% of the lower blocks, at least one). Every test block is evaluated.
The case publishes metrics only: the dataset states no licence for redistributing its fields."""
from __future__ import annotations

from ..datasets.sdrbench import SDRBenchReader
from .base import BOUNDS, Case, SDRBENCH_REASON, declared, make_expect

CASE = Case(
    id="nyx",
    title={"en": "Nyx baryon density", "es": "Densidad bariónica de Nyx"},
    category={"en": "Volume from a simulation", "es": "Volumen de una simulación"},
    real_or_synthetic="real",
    dataset_id="sdrbench-nyx",
    variable="baryon_density",
    unit="dimensionless (mean-normalized)",
    domain_kind="grid",
    shape=(128, 128, 128),
    bounds=BOUNDS,
    default_bound="e1e-3",
    methods=declared("grid"),
    expect=make_expect(declared("grid")),
    publish="metrics-only",
    publish_reason=SDRBENCH_REASON,
    reader=SDRBenchReader((512, 512, 512), (128, 128, 128), "<f4", "baryon_density"),
    baseline_tokenizer=False,
    max_bpv=32.0,
    split_spec={"policy": "spatial", "file": "512x512x512/baryon_density.f32", "axis": 0, "evaluate": "all", "note": {
        "en": "SDRBench Nyx: the 512x512x512 volume cut into blocks of 128x128x128; spatial split at the mid plane of axis 0: the lower blocks train and validation (validation: the last 10%, at least one block), the upper blocks test. Every test block is evaluated. Metrics only: the dataset states no licence for field copies.",
        "es": "SDRBench Nyx: el volumen de 512x512x512 cortado en bloques de 128x128x128; partición espacial en el plano medio del eje 0: los bloques inferiores son entrenamiento y validación (validación: el último 10%, al menos un bloque), los superiores son prueba. Se evalúa cada bloque de prueba. Solo métricas: el conjunto no declara licencia para copias de los campos."}},
)
