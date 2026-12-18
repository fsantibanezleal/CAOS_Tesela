# Notebook coverage for multiple contract catalogs

Status: live

Issue [#194](https://github.com/fsantibanezleal/CAOS_PRODUCT_TEMPLATE/issues/194).

## Pre-code requirement record

The depth checker reads `docs/contracts/catalog.md` by default. A product with other authoritative catalogs may declare `contract_catalogs` as a list of repository-relative Markdown paths in `product.json`. The list includes the default catalog. Catalog identity is its resolved path within the checkout. A repeated, missing, unreadable or outside path fails admission.

The default catalog keeps its current contract table. Each additional catalog supplies one visible `## Contract inventory` section containing `id | version | schema`. The schema cell is an existing checkout-relative JSON schema path. Contract IDs are unique within and across the declared catalogs. The checker requires coverage of their union in both language trees. Existing products with no declaration continue through the default catalog.

Checks exercise the current single-catalog path, an additional-only ID without coverage, the same ID mapped in both trees, duplicate IDs, missing baseline declaration, malformed or escaping schema paths, and escaped or unreadable catalog paths. The checker reads files and parses JSON and Markdown without running notebook cells, schema code, or pipeline code.

## Current EARS reconciliation

These stable IDs map the pre-code requirement to the implemented gates. Independent review and release remain separate from the current source test results.

| ID | Requirement | Gate |
| --- | --- | --- |
| NCC-001 | WHEN `contract_catalogs` is absent, THE depth checker SHALL require the existing default catalog inventory and refuse a missing default catalog. | `tests/adversarial/test_check_notebook_depth.py::test_adversarial_inventory_admission`, `tests/adversarial/test_check_notebook_depth.py::test_committed_curriculum_meets_current_depth` |
| NCC-002 | WHEN `contract_catalogs` is present, THE depth checker SHALL require a list of existing, distinct checkout-relative Markdown paths including the exact default catalog. | `tests/adversarial/test_check_notebook_depth.py::test_contract_catalog_manifest_refuses_invalid_inventory` |
| NCC-003 | WHEN an additional catalog is named, THE depth checker SHALL require a visible `Contract inventory` section with one contiguous `id`, `version` and `schema` table, accept optional outer pipes, and resolve each schema cell to an existing contained JSON file. | `tests/adversarial/test_check_notebook_depth.py::test_additional_contract_inventory_must_be_visible`, `tests/adversarial/test_check_notebook_depth.py::test_additional_contract_catalog_refuses_bad_schema_or_reused_id`, `tests/adversarial/test_check_notebook_depth.py::test_additional_contract_inventory_refuses_split_tables`, `tests/adversarial/test_check_notebook_depth.py::test_additional_contract_inventory_accepts_omitted_outer_pipes` |
| NCC-004 | IF an additional catalog repeats a contract ID from another declared catalog, THEN THE depth checker SHALL refuse the inventory and identify the collision. | `tests/adversarial/test_check_notebook_depth.py::test_additional_contract_catalog_refuses_bad_schema_or_reused_id` |
| NCC-005 | WHEN declared catalogs are admitted, THE depth checker SHALL require each contract ID in their union to map to existing notebook files in both language trees. | `tests/adversarial/test_check_notebook_depth.py::test_requires_additional_catalog_coverage_in_both_languages` |
| NCC-006 | THE depth checker SHALL read the contract and notebook inventories without running notebook cells, schema code or pipeline code. | `tests/adversarial/test_check_notebook_depth.py::test_adversarial_static_cli_refuses_bad_notebook_without_execution` |
