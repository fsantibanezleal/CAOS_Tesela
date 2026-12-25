"""The independent run is the unit of the matrix's statistics: the run bootstrap and the one-pair-per-run Wilcoxon test of
``pipeline.stats``, the run id the preprocess stage writes and the evaluate stage copies, and the run counts of the export."""
from __future__ import annotations

import json

import numpy as np
import pytest
from scipy import stats as scipy_stats
from wellfile import write_well

from pipeline import fixtures, stats
from pipeline.cases import base, fx_grid
from pipeline.datasets.the_well import TheWellReader
from pipeline.roots import Tesela
from pipeline.stages import export, preprocess, split


def singletons(n: int) -> list[str]:
    return [f"00-{i:04d}" for i in range(n)]


def rec(i: int, bits: int, run: str, *, method: str = "lorenzo", learned: dict | None = None) -> dict:
    row = {"sample_id": f"s{i:03d}", "run": run, "method_id": method, "payload_bits": bits, "n_values": 1000, "bpv": bits / 1000,
           "max_err_over_eps": 0.5, "rel_l2": 1e-3 + i * 1e-6, "psnr": 60.0 + i, "integral_err_over_tau": 0.4,
           "encode_ms": 1.0 + i, "decode_ms": 2.0 + i, "decoders": {"cpu": 0.5, "cuda": None, "browser": None},
           "rel_l2_weighted": 2e-3 + i * 1e-6, "spectrum_kept": 0.5 + i * 0.01, "stream_bits": {"residual": bits}}
    if learned is not None:
        row["learned_stats"] = learned
    return row


def reference_ci(values: list[float], runs: list[str]) -> tuple[float, float]:
    """The run bootstrap written the plain way: draw the runs, pool their fields, take the median."""
    order = list(dict.fromkeys(runs))
    groups = [[v for v, r in zip(values, runs) if r == g] for g in order]
    rng = np.random.default_rng(stats.BOOTSTRAP_SEED)
    draws = rng.integers(0, len(groups), size=(stats.N_RESAMPLES, len(groups)))
    meds = [np.median([x for g in row for x in groups[g]]) for row in draws]
    lo, hi = np.percentile(meds, stats.INTERVAL)
    return float(lo), float(hi)


# ---- the interval ---------------------------------------------------------------------------------------------------------------

# literals: what ``bootstrap_ci`` returned on these vectors before it took runs
VECTORS = [
    ([(i * 37 % 101) / 7.0 + 0.013 * i for i in range(36)],
     {"median": 7.175642857142858, "ci_low": 5.297748214285714, "ci_high": 9.825}),
    ([2.0 * ((i * 29) % 17) + i / 3.0 for i in range(10)],
     {"median": 17.333333333333336, "ci_low": 9.833333333333332, "ci_high": 24.666666666666668}),
    ([1.25, 3.5, 0.75, 9.0, 2.5, 4.125, 6.0, 1.0, 7.25, 5.5, 8.5], {"median": 4.125, "ci_low": 1.25, "ci_high": 7.25}),
]


@pytest.mark.parametrize("values,expected", VECTORS)
def test_one_field_per_run_gives_the_field_bootstrap_bit_for_bit(values, expected) -> None:
    assert stats.bootstrap_ci(values, singletons(len(values))) == expected
    assert stats.ci(values, singletons(len(values))) == expected


def test_unequal_runs_match_the_plain_run_bootstrap() -> None:
    values = [(i * 53 % 47) / 3.0 + 0.1 * i for i in range(17)]
    sizes = [3, 2, 3, 2, 3, 2, 2]
    runs = [f"00-{g:04d}" for g, n in enumerate(sizes) for _ in range(n)]
    got = stats.bootstrap_ci(values, runs)
    assert (got["ci_low"], got["ci_high"]) == reference_ci(values, runs)
    assert got["median"] == float(np.median(values))


def test_runs_of_identical_fields_give_the_interval_of_the_run_values_wider_than_the_field_one() -> None:
    per_run = [1.0, 4.0, 5.0, 9.0, 12.0, 20.0]
    values = [v for v in per_run for _ in range(6)]
    runs = [f"00-{g:04d}" for g in range(len(per_run)) for _ in range(6)]
    by_run = stats.bootstrap_ci(values, runs)
    of_runs = stats.bootstrap_ci(per_run, singletons(len(per_run)))
    by_field = stats.bootstrap_ci(values, singletons(len(values)))
    assert (by_run["ci_low"], by_run["ci_high"]) == (of_runs["ci_low"], of_runs["ci_high"])
    assert by_run["ci_high"] - by_run["ci_low"] > by_field["ci_high"] - by_field["ci_low"]


def test_a_single_run_of_several_fields_resamples_its_fields() -> None:
    values = [3.0, 1.0, 4.0, 1.5, 5.0, 9.0, 2.0, 6.0]
    got = stats.bootstrap_ci(values, ["00-0000"] * len(values))
    assert got == stats.bootstrap_ci(values, singletons(len(values)))


def test_one_field_has_no_interval() -> None:
    assert stats.bootstrap_ci([7.0], ["00-0000"]) == {"median": 7.0, "ci_low": 7.0, "ci_high": 7.0}


def test_runs_have_no_default_and_must_match_the_values() -> None:
    with pytest.raises(TypeError):
        stats.bootstrap_ci([1.0, 2.0])  # type: ignore[call-arg]
    with pytest.raises(TypeError):
        stats.ci([1.0, 2.0])  # type: ignore[call-arg]
    with pytest.raises(ValueError, match="run"):
        stats.bootstrap_ci([1.0, 2.0], ["00-0000"])


# ---- the paired test ------------------------------------------------------------------------------------------------------------

def paired(runs: list[str], a: list[int], b: list[int]):
    rows_a = [rec(i, v, r, method="certified") for i, (v, r) in enumerate(zip(a, runs))]
    rows_b = [rec(i, v, r) for i, (v, r) in enumerate(zip(b, runs))]
    return stats.compare("c", "e1e-3", "certified", rows_a, "lorenzo", rows_b)


def test_the_wilcoxon_takes_one_pair_per_run() -> None:
    runs = [f"00-{g:04d}" for g in range(4) for _ in range(9)]
    b = [1000 + 10 * g + k for g in range(4) for k in range(9)]
    a = [v + 20 * (g + 1) + (i % 3) for i, (v, g) in enumerate(zip(b, [g for g in range(4) for _ in range(9)]))]
    assert scipy_stats.wilcoxon(a, b).pvalue < 1e-6, "the planted case is significant when the fields are taken as independent"
    cmp = paired(runs, a, b)
    assert cmp["wilcoxon_p"] == 0.125 and cmp["n"] == 36 and cmp["n_runs"] == 4 and cmp["reason"] is None
    assert cmp["median_ratio"] == float(np.median(np.array(a, float) / np.array(b, float))), "the point estimate stays over the fields"


def test_one_field_per_run_is_the_field_test_bit_for_bit() -> None:
    a = [1000 + (i * 53 % 31) for i in range(12)]
    b = [1000 + (i * 71 % 37) for i in range(12)]
    cmp = paired(singletons(12), a, b)
    assert cmp["wilcoxon_p"] == 0.5771484375 and cmp["n_runs"] == 12


def test_a_comparison_of_one_run_has_no_p_and_says_why() -> None:
    cmp = paired(["00-0000"] * 5, [1, 2, 3, 4, 5], [2, 3, 5, 7, 11])
    assert cmp["wilcoxon_p"] is None and cmp["n"] == 5 and cmp["n_runs"] == 1
    assert "one run" in cmp["reason"]["en"] and "una sola corrida" in cmp["reason"]["es"]


def test_a_comparison_of_one_pair_says_fewer_than_two_fields() -> None:
    cmp = paired(["00-0000"], [1], [2])
    assert cmp["wilcoxon_p"] is None and cmp["n_runs"] == 1 and "Fewer than two" in cmp["reason"]["en"]


def test_equal_run_means_give_p_one_with_the_reason() -> None:
    runs = ["00-0000", "00-0000", "00-0001", "00-0001"]
    cmp = paired(runs, [10, 30, 40, 60], [20, 20, 50, 50])  # the fields differ, the run means do not
    assert cmp["wilcoxon_p"] == 1.0 and "equal" in cmp["reason"]["en"] and cmp["n_runs"] == 2


def test_the_run_count_is_that_of_the_paired_fields() -> None:
    rows_a = [rec(i, 10 + i, f"00-{i:04d}", method="certified") for i in range(5)]
    rows_b = [rec(i, 12 + 2 * i, f"00-{i:04d}") for i in range(3)]
    cmp = stats.compare("c", "e1e-3", "certified", rows_a, "lorenzo", rows_b)
    assert cmp["n"] == 3 and cmp["n_runs"] == 3


# ---- the run id -----------------------------------------------------------------------------------------------------------------

def test_the_run_id_is_the_file_position_and_the_run_of_the_sample() -> None:
    sizes = [3, 2, 4]
    assert [split.run_id(2, sizes, i) for i in range(9)] == ["02-0000"] * 3 + ["02-0001"] * 2 + ["02-0002"] * 4
    for bad in (-1, 9):
        with pytest.raises(IndexError):
            split.run_id(0, sizes, bad)


def test_the_readers_state_their_runs(tmp_path) -> None:
    path = tmp_path / "f.hdf5"
    write_well(path, n_traj=3, n_time=4, shape=(8, 12))
    assert TheWellReader("density").group_sizes(path) == [4, 4, 4]
    raw = tmp_path / "f.f32"
    np.zeros((3, 32, 32), dtype="<f4").tofile(raw)
    assert fx_grid.CASE.reader.group_sizes(raw) == [1, 1, 1]
    assert "group_sizes" in vars(base.Reader)


@pytest.fixture
def two_test_files(tmp_path):
    """A case on a small The Well-like dataset with one train file and two test files of two trajectories of four steps."""
    tree = Tesela(tmp_path / "tesela")
    raw = tree.raw_dir("mini")
    for i, n in enumerate(["train/a.hdf5", "test/c.hdf5", "test/d.hdf5"]):
        write_well(raw / n, n_traj=2, n_time=4, shape=(16, 32), seed=i)
    case, source, spl = fixtures.mini_case(raw, ["train/a.hdf5"], ["test/c.hdf5", "test/d.hdf5"])
    return tree, case, source, spl


def test_preprocess_writes_the_run_and_samples_of_two_files_never_share_it(two_test_files) -> None:
    tree, case, source, spl = two_test_files
    records = preprocess.run(case, source, spl, tree)
    assert {s: r["run"] for s, r in records.items()} == {
        "test-01-00002": "01-0000", "test-01-00005": "01-0001", "test-02-00002": "02-0000", "test-02-00005": "02-0001"}


def test_two_samples_of_one_trajectory_share_the_run(two_test_files) -> None:
    tree, case, source, spl = two_test_files
    spl["evaluate"] = [{"file": "test/c.hdf5", "start": 1, "stop": 4, "step": 1}]
    records = preprocess.run(case, source, spl, tree)
    assert [r["run"] for r in records.values()] == ["01-0000"] * 3


def test_a_record_without_a_run_is_derived_again(two_test_files) -> None:
    tree, case, source, spl = two_test_files
    records = preprocess.run(case, source, spl, tree)
    sid, rec_ = next(iter(records.items()))
    path = tree.fields_dir("mini") / f"{sid}.json"
    old = {k: v for k, v in json.loads(path.read_text(encoding="utf-8")).items() if k != "run"}
    path.write_text(json.dumps(old), encoding="utf-8")
    with pytest.raises(preprocess.FieldRecordError, match="schema"):
        preprocess.load_record(tree, "mini", sid)
    again = preprocess.ensure_records(case, source, spl, tree)
    assert again[sid]["run"] == rec_["run"] and preprocess.load_record(tree, "mini", sid).header["run"] == rec_["run"]


def test_evaluate_copies_the_run_of_the_field_record(world) -> None:
    for (mid, tag), rows in world.results.items():
        for r in rows:
            assert r["run"] == preprocess.load_record(world.tree, world.case.id, r["sample_id"]).header["run"], (mid, tag)
    assert {r["run"] for rows in world.results.values() for r in rows} == {"00-0000"}


# ---- the export -----------------------------------------------------------------------------------------------------------------

def uneven(method: str = "lorenzo", offset: int = 0, **kw) -> list[dict]:
    sizes = [3, 2, 3, 2]
    runs = [f"00-{g:04d}" for g, n in enumerate(sizes) for _ in range(n)]
    return [rec(i, 100 + offset + 17 * ((i * 7) % 10) + i, r, method=method, **kw) for i, r in enumerate(runs)]


def test_a_cell_counts_its_runs_and_resamples_them() -> None:
    rows = uneven(learned={"codebook_size": 8, "n_used": 4, "perplexity": 3.0, "n_symbols": 9})
    cell = export.build_cell("c", "vqvae", "e1e-3", rows, len(rows), None)
    runs = [r["run"] for r in rows]
    assert cell["n"] == 10 and cell["n_runs"] == 4 and cell["interval_reason"] is None
    for key, field, digits3 in (("bpv", "bpv", False), ("rel_l2", "rel_l2", False), ("psnr", "psnr", False),
                                ("rel_l2_weighted", "rel_l2_weighted", False), ("spectrum_kept", "spectrum_kept", False),
                                ("encode_ms", "encode_ms", True), ("decode_ms", "decode_ms", True)):
        lo, hi = reference_ci([r[field] for r in rows], runs)
        if digits3:
            lo, hi = stats.sig3(lo), stats.sig3(hi)
        assert (cell[key]["ci_low"], cell[key]["ci_high"]) == (lo, hi), key


def test_the_learned_statistics_resample_runs() -> None:
    rows = uneven()
    for i, r in enumerate(rows):
        r["learned_stats"] = {"codebook_size": 64, "n_used": 1 + 6 * i, "perplexity": 1.0 + i * i, "n_symbols": 64}
    cell = export.build_cell("c", "vqvae", "e1e-3", rows, len(rows), None)
    runs = [r["run"] for r in rows]
    got = cell["learned_stats"]["perplexity"]
    assert (got["ci_low"], got["ci_high"]) == reference_ci([r["learned_stats"]["perplexity"] for r in rows], runs)
    got = cell["learned_stats"]["codebook_usage"]
    assert (got["ci_low"], got["ci_high"]) == reference_ci([r["learned_stats"]["n_used"] / 64 for r in rows], runs)


def test_a_cell_of_one_volume_says_that_its_interval_describes_that_run() -> None:
    rows = [rec(i, 100 + i, "00-0000") for i in range(8)]
    cell = export.build_cell("nyx", "lorenzo", "e1e-3", rows, 8, None)
    assert cell["n"] == 8 and cell["n_runs"] == 1
    assert "one volume" in cell["interval_reason"]["en"] and "one run" in cell["interval_reason"]["en"]
    assert "un solo volumen" in cell["interval_reason"]["es"]
    assert cell["bpv"]["ci_low"] < cell["bpv"]["median"] < cell["bpv"]["ci_high"]


def test_failed_and_unmeasured_cells_count_the_runs_of_the_records_they_have() -> None:
    reason = {"en": "x", "es": "x"}
    partial = export.build_cell("c", "lorenzo", "e1e-3", uneven()[:5], 10, None)
    assert partial["status"] == "failed" and partial["n"] == 5 and partial["n_runs"] == 2
    failed = export.build_cell("c", "lorenzo", "e1e-3", [], 10, {"count": 10, "reason": "no"})
    assert failed["n_runs"] == 0
    for cell in (export.not_applicable_cell("c", "lorenzo", "e1e-3", reason), export.not_measured_cell("c", "lorenzo", "e1e-3", reason)):
        assert cell["n"] == 0 and cell["n_runs"] == 0


def test_the_comparisons_and_the_ablation_rows_count_runs() -> None:
    results = {"certified": uneven("certified"), "lorenzo": uneven("lorenzo", 3),
               "certified-projection": uneven("certified"), "certified-beta-fixed": uneven("certified", 5)}
    for rows in results.values():
        for r in rows:
            r["stream_bits"] = {"codes": r["payload_bits"]}
    comps = export.build_comparisons("c", "e1e-3", results)
    assert comps and all(c["n"] == 10 and c["n_runs"] == 4 for c in comps)
    table = next(t for t in export.ablation_tables("c", "e1e-3", results) if t["group"] == "projection")
    by = {r["method_id"]: r for r in table["rows"]}
    assert by["certified-projection"]["n_runs"] == 4 and by["certified-anchor-means"]["n_runs"] == 0
    lo, hi = reference_ci([r["payload_bits"] for r in results["certified-projection"]], [r["run"] for r in results["certified-projection"]])
    assert (by["certified-projection"]["bits"]["ci_low"], by["certified-projection"]["bits"]["ci_high"]) == (lo, hi)
