# SDD Python parse reuse

| ID | statement | gate |
| --- | --- | --- |
| SPR-001 | THE SDD checker SHALL reuse at most128 Python syntax trees within one process, keyed by resolved path and freshly read full source text, without retaining parse failures or weakening existing gate/skip findings. | `tests/template/adversarial/test_sdd_parse_reuse.py::test_adversarial_mutation_same_size_and_mtime_is_reread`; `tests/template/adversarial/test_sdd_parse_reuse.py::test_adversarial_parse_failure_is_not_cached`; `tests/template/adversarial/test_sdd_parse_reuse.py::test_repeated_gate_and_skip_share_the_same_parse` |
