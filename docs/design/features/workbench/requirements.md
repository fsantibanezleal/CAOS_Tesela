# Requirements: the example workbench, end to end

EARS (Mavin et al., RE'09, doi:10.1109/RE.2009.9). Every requirement names the gate that fails when it is violated.

| ID | Requirement | Gate |
|---|---|---|
| EX-001 | WHEN the bake runs a case, THE pipeline SHALL fail if a result metric lies outside the range the case declares, naming the metric. | `tests/test_expect.py::test_a_value_outside_its_range_is_named` |
| EX-002 | THE pipeline SHALL write identical artifacts for the same case, inputs and seed. | `tests/test_pipeline_smoke.py::test_adversarial_same_inputs_bake_identical_bytes_and_a_changed_byte_of_equal_size_is_seen` |
| EX-003 | IF a test changes, creates, restores or deletes committed artifacts relative to session start, THEN THE test session SHALL fail and name the files; unchanged preexisting Git-dirty deletions SHALL not count as test mutations. | `tests/conftest.py`, `tests/adversarial/test_artifact_snapshot.py::test_unchanged_preexisting_deletion_is_not_a_test_mutation`, `tests/adversarial/test_artifact_snapshot.py::test_actual_in_session_mutations_still_fail`, `tests/adversarial/test_artifact_snapshot.py::test_restoring_exact_original_bytes_is_still_a_creation` |
| EX-004 | WHEN a field record is absent, has a wrong size or hash, or holds a NaN or an infinite value, THE pipeline SHALL reject the record with its reason, never coerce it. | `tests/contracts/test_fields.py::test_adversarial_a_record_with_a_non_finite_value_is_rejected_not_coerced` |
| EX-005 | THE web SHALL read exactly the keys the pipeline writes, with their types, in every committed artifact. | `frontend/src/lib/contract.test.ts::the index conforms, names a baked default case and lists the matrix` (and, per case, the manifest, bundle and recovery-fixture tests, over the bake and the provider tree) |
| EX-008 | IF an artifact answers anything but JSON, THEN THE web SHALL raise an error naming the file. | `frontend/src/api/artifacts.test.ts::adversarial: refuses an HTML answer (the host fallback for a missing file)` |
| EX-009 | WHEN a reader opens any route directly, with or without a trailing slash, THE site SHALL answer 200 with that route. | `frontend/scripts/materialize-routes.mjs`, measured by `frontend/scripts/gate.mjs` (G4) |
| EX-010 | WHILE the App route is open at 1280x800 or larger, THE drawn views SHALL cover at least half of the viewport. | `frontend/scripts/gate.mjs` (G6) |
| EX-011 | WHEN any registered control changes, THE workbench SHALL change the selection key, and no view SHALL keep an earlier key. | `frontend/scripts/gate.mjs` (G9) |
| EX-012 | THE repository SHALL state its version in VERSION only. | `scripts/check_version_coherence.py` |
| EX-018 | WHEN the story's callout cards are laid out in the shell's header placement, THE story stage SHALL start its drawing under the band the cards measure (`onLayout`, shell 0.24.0) and map every anchor into the drawing, and on a phone SHALL set its stage floor to that band plus the drawing's 490 px, so that no card covers its own subject and the drawing keeps its controls and labels at any size, theme or language. | `frontend/src/pages/Story.test.tsx::never lands an anchor inside the band, whatever its fraction`; the shell gate G21 (`npm run gate`) |
