"""Small cases on synthetic files in the format of each host, declared like the real ones, for the tests that bake a case of a
domain kind through every stage: a second regular-grid case (PDEBench layout), a sphere-grid case (WeatherBench 2 Zarr), a
mesh case with a mesh per sample (AirfRANS archive) and a metrics-only volume of float64 blocks (SDRBench raw array)."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from hostfiles import write_airfrans, write_era5, write_pdebench_flat

from pipeline.cases.base import ALL_METHODS, BOUNDS, NO_PREDICTOR, SDRBENCH_REASON, Case, make_expect
from pipeline.datasets.airfrans import AirfRANSReader
from pipeline.datasets.pdebench import PDEBenchReader
from pipeline.datasets.sdrbench import SDRBenchReader
from pipeline.datasets.weatherbench2 import WeatherBench2Reader
from pipeline.roots import Tesela
from pipeline.stages import split as split_stage


@dataclass
class Toy:
    case: Case
    source: dict
    split: dict
    tree: Tesela
    raw_file: Path


def _source(dataset_id: str, files: list[tuple[str, Path]], licence: dict | None = None) -> dict:
    lic = {"id": "CC-BY-4.0", "url": "https://creativecommons.org/licenses/by/4.0/", "attribution": "tests", "share_alike": False,
           "publish_fields": True} | (licence or {})
    return {"schema": "tesela.source/v1", "dataset_id": dataset_id, "title": {"en": "Toy", "es": "Juguete"}, "publisher": "tests",
            "url": "https://example.invalid/toy", "licence": lic, "citation": {"text": "tests", "doi": None}, "access": "https",
            "files": [{"name": n, "url": f"https://example.invalid/{n}", "bytes": max(1, p.stat().st_size),
                       "sha256": hashlib.sha256(p.read_bytes()).hexdigest(), "md5": None, "role": "all"} for n, p in files],
            "variables": [{"name": "v", "unit": "u", "description": {"en": "v", "es": "v"}}], "retrieved": "2026-12-18"}


def _finish(case: Case, source: dict, raw_file: Path, tree: Tesela, spec: dict, n_evaluate: int) -> Toy:
    spl = split_stage.build_split(case.id, source, case.reader, raw_file, spec, bad=[], n_evaluate=n_evaluate)
    split_stage.check(spl, source)
    return Toy(case, source, spl, tree, raw_file)


def smooth(shape, seed: int, scale: float = 1.0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    grids = np.meshgrid(*[np.linspace(0, 1, n) for n in shape], indexing="ij")
    base = sum(np.sin((k + 2) * np.pi * g) for k, g in enumerate(grids))
    return scale * (base + 0.01 * rng.standard_normal(shape))


def grid_case(base: Path) -> Toy:
    tree = Tesela(base / "tesela")
    path = tree.raw_dir("toy-darcy") / "darcy.hdf5"
    path.parent.mkdir(parents=True, exist_ok=True)
    write_pdebench_flat(path, n=40, shape=(32, 32))
    import h5py
    with h5py.File(path, "r+") as f:
        t = f["tensor"]
        for i in range(40):
            t[i, 0] = smooth((32, 32), i).astype("float32")
    source = _source("toy-darcy", [("darcy.hdf5", path)])
    case = Case(id="toy-darcy", title={"en": "Toy", "es": "Juguete"}, category={"en": "Toy", "es": "Juguete"}, real_or_synthetic="real",
                dataset_id="toy-darcy", variable="v", unit="u", domain_kind="grid", shape=(32, 32), bounds=BOUNDS, default_bound="e1e-3",
                methods=ALL_METHODS, expect=make_expect(ALL_METHODS), publish="fields", reader=PDEBenchReader("flat", "tensor"),
                baseline_tokenizer=False)
    return _finish(case, source, path, tree, {"policy": "contiguous", "file": "darcy.hdf5"}, 4)


def latlon_case(base: Path) -> Toy:
    tree = Tesela(base / "tesela")
    raw = tree.raw_dir("toy-era5") / "era5"
    field = write_era5(raw, n_time=64, n_lat=16, n_lon=32, chunk=16)
    from hostfiles import write_zarr_v2
    lat = np.linspace(-84.0, 84.0, 16)
    cos = np.cos(np.deg2rad(lat))[None, :, None]
    lon = np.arange(32) / 32 * 2 * np.pi
    t2m = (255.0 + 25.0 * cos * (1 + 0.3 * np.sin(lon)[None, None, :]) + np.arange(64)[:, None, None] * 0.05
           + 0.01 * np.random.default_rng(0).standard_normal((64, 16, 32))).astype("float32")
    write_zarr_v2(raw, "2m_temperature", np.ascontiguousarray(np.transpose(t2m, (0, 2, 1))), chunk=16, dims=["time", "longitude", "latitude"])
    write_zarr_v2(raw, "latitude", lat, chunk=16, dims=["latitude"])
    del field
    names = sorted(str(p.relative_to(raw.parent)).replace("\\", "/") for p in raw.rglob("*") if p.is_file())
    source = _source("toy-era5", [(n, raw.parent / n) for n in names])
    for f in source["files"]:
        f["role"] = "metadata" if f["name"].rsplit("/", 1)[-1].startswith(".") else ("grid" if "/latitude/" in f["name"] or "/longitude/" in f["name"] or "/time/" in f["name"] else "all")
    path = raw / "2m_temperature" / ".zarray"
    spec = {"policy": "temporal", "file": "era5/2m_temperature/.zarray", "train": ["1959-01-01", "1959-01-09"],
            "val": ["1959-01-09", "1959-01-11"], "test": ["1959-01-11", "1959-01-17"]}
    case = Case(id="toy-era5", title={"en": "Toy", "es": "Juguete"}, category={"en": "Toy", "es": "Juguete"}, real_or_synthetic="real",
                dataset_id="toy-era5", variable="v", unit="K", domain_kind="latlon", shape=(16, 32), bounds=BOUNDS, default_bound="e1e-3",
                methods=NO_PREDICTOR, expect=make_expect(NO_PREDICTOR), publish="fields", reader=WeatherBench2Reader(),
                weights="cos-latitude", baseline_tokenizer=False)
    return _finish(case, source, path, tree, spec, 4)


def mesh_case(base: Path) -> Toy:
    tree = Tesela(base / "tesela")
    path = tree.raw_dir("toy-airfrans") / "Dataset.zip"
    path.parent.mkdir(parents=True, exist_ok=True)
    write_airfrans(path, names=tuple(f"sim{k}" for k in range(12)), n_train=8)
    source = _source("toy-airfrans", [("Dataset.zip", path)], {"id": "ODbL-1.0", "share_alike": True})
    case = Case(id="toy-airfrans", title={"en": "Toy", "es": "Juguete"}, category={"en": "Toy", "es": "Juguete"}, real_or_synthetic="real",
                dataset_id="toy-airfrans", variable="v", unit="u", domain_kind="mesh2d", shape=(), bounds=BOUNDS, default_bound="e1e-3",
                methods=NO_PREDICTOR, expect=make_expect(NO_PREDICTOR), publish="fields", reader=AirfRANSReader("p"),
                weights="lumped-area", per_sample=True, baseline_tokenizer=False)
    return _finish(case, source, path, tree, {"policy": "official", "file": "Dataset.zip", "val_share": 0.25}, 4)


def volume_case(base: Path) -> Toy:
    tree = Tesela(base / "tesela")
    path = tree.raw_dir("toy-miranda") / "density.d64"
    path.parent.mkdir(parents=True, exist_ok=True)
    smooth((32, 32, 64), 7, 2.0).astype("<f8").tofile(path)
    source = _source("toy-miranda", [("density.d64", path)], {"id": "none-stated", "url": None, "publish_fields": False})
    case = Case(id="toy-miranda", title={"en": "Toy", "es": "Juguete"}, category={"en": "Toy", "es": "Juguete"}, real_or_synthetic="real",
                dataset_id="toy-miranda", variable="v", unit="u", domain_kind="grid", shape=(16, 16, 16), bounds=BOUNDS,
                default_bound="e1e-3", methods=ALL_METHODS, expect=make_expect(ALL_METHODS, 64.0), publish="metrics-only", publish_reason=SDRBENCH_REASON,
                reader=SDRBenchReader((32, 32, 64), (16, 16, 16), "<f8", "v"), baseline_tokenizer=False, max_bpv=64.0)
    return _finish(case, source, path, tree, {"policy": "spatial", "file": "density.d64", "axis": 0, "evaluate": "all"}, 4)


KINDS = {"grid": grid_case, "latlon": latlon_case, "mesh": mesh_case, "volume": volume_case}
