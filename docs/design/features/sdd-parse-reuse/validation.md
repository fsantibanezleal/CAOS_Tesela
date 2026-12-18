# Parse reuse validation

| requirement | adversarial check | gate |
| --- | --- | --- |
| SPR-001 | Rewrite a live gate as an absent or skipped gate at the same path, size and restored modification time within one process; prove fresh verdicts, repeated parse reuse, syntax failures reattempted and bounded entries. | `tests/template/adversarial/test_sdd_parse_reuse.py::test_adversarial_mutation_same_size_and_mtime_is_reread`; `tests/template/adversarial/test_sdd_parse_reuse.py::test_adversarial_parse_failure_is_not_cached` |
