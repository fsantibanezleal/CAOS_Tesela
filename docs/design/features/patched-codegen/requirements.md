# Patched contract-generation dependency

| ID | Requirement | Verification |
|---|---|---|
| PCG-001 | THE generator SHALL use minimatch 11.0.10 while retaining the audited Redocly original and adapted source hashes. | `frontend/scripts/codegen-compatibility.test.mjs` |
| PCG-002 | IF superseded minimatch 11.0.1 is installed, THEN THE generator SHALL refuse before changing vendor source. | `frontend/scripts/codegen-compatibility.test.mjs` |
| PCG-003 | THE preparation SHALL preserve refusal of unexpected versions, modified vendor bytes and shared or linked writable files. | `frontend/scripts/codegen-compatibility.test.mjs` |
