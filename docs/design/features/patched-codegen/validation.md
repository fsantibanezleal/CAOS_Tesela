# Contract-generation adversaries

| requirement | adversarial check | gate |
|---|---|---|
| PCG-001 | The real vendor fixture must adapt only the audited binding and reject changed source bytes. Local-only: this fixture requires Node and installed frontend dependencies. | `tests/adversarial/test_codegen_compatibility.py::test_adversarial_codegen_dependency_boundary` |
| PCG-002 | Install superseded minimatch 11.0.1 in the fixture and require refusal before any vendor write. Local-only: this fixture requires Node and installed frontend dependencies. | `tests/adversarial/test_codegen_compatibility.py::test_adversarial_codegen_dependency_boundary` |
| PCG-003 | Plant unsupported versions, mixed bindings, external directory aliases and shared hard links; require refusal without altering the source. Local-only: this fixture requires Node and installed frontend dependencies. | `tests/adversarial/test_codegen_compatibility.py::test_adversarial_codegen_dependency_boundary` |
