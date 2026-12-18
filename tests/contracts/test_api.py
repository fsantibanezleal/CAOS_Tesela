"""Catalog row api 1.0.0: the dormant FastAPI app serves every committed document as docs/contracts/api.openapi.json
declares, answers 503 with the declared state when a document is absent, 404 for an unknown case or artifact, and never
leaves the derived root. DATA_DIR selects the tree (the swap test runs the same assertions on the provider fixture tree
and on the bake), and serves the binary file of a bound as application/octet-stream."""
from __future__ import annotations

import sys

import pytest
from contract_schemas import DERIVED_ROOTS, OPENAPI, ROOT, load_json, response_errors

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

sys.path.insert(0, str(ROOT))

UNAVAILABLE_INDEX = {"en": "The pipeline has not baked this build.", "es": "El pipeline no ha generado esta versión."}
UNAVAILABLE_MATRIX = {"en": "The method matrix has not been exported.", "es": "La matriz de métodos no se ha exportado."}
UNAVAILABLE_READINESS = {"en": "The readiness document is not in this build.",
                         "es": "El documento de disponibilidad no está en esta versión."}


def client(monkeypatch: pytest.MonkeyPatch, data_dir) -> TestClient:
    monkeypatch.setenv("DATA_DIR", str(data_dir))
    from app.main import create_app

    return TestClient(create_app())


def get_checked(c: TestClient, path: str, template: str, expect: int):
    """GET ``path``, require ``expect`` and the body the OpenAPI document declares for ``template``."""
    r = c.get(path)
    assert r.status_code == expect, f"{path}: {r.status_code} {r.text[:200]}"
    body = r.json()
    assert response_errors(template, "get", expect, body) == [], path
    return body


def route_sets(app, document: dict) -> tuple[set, set]:
    """(routes the app serves, routes the OpenAPI ``document`` declares), each as (path, METHOD). The app's own generated
    schema lists every route the app serves (included routers are wrapped in fastapi 0.143); it is cached, so a route
    mounted after the first call needs the cache dropped."""
    app.openapi_schema = None
    served = {(p, m.upper()) for p, ops in app.openapi()["paths"].items() for m in ops}
    declared = {(p, m.upper()) for p, ops in document["paths"].items() for m in ops}
    return served, declared


def test_routes_match_the_openapi_document(monkeypatch, tmp_path):
    served, declared = route_sets(client(monkeypatch, tmp_path).app, load_json(OPENAPI))
    assert served == declared


def test_adversarial_an_undeclared_route_and_a_missing_route_fail_the_comparison(monkeypatch, tmp_path):
    document = load_json(OPENAPI)
    # a route the app serves and the document does not declare
    app = client(monkeypatch, tmp_path).app

    @app.get("/api/planted")
    def planted() -> dict:
        return {}

    served, declared = route_sets(app, document)
    assert served != declared and served - declared == {("/api/planted", "GET")}, (served - declared, declared - served)
    # a route the document declares and the app does not serve: a path removed from a copy of the document...
    app = client(monkeypatch, tmp_path).app
    path = "/api/cases"
    assert path in document["paths"], "the plant would remove nothing"
    shorter = {**document, "paths": {p: ops for p, ops in document["paths"].items() if p != path}}
    served, declared = route_sets(app, shorter)
    assert served != declared and {p for p, _ in served - declared} == {path}, (served - declared, declared - served)
    # ...and a path declared that the app never mounts
    longer = {**document, "paths": {**document["paths"], "/api/never-mounted": {"get": {}}}}
    served, declared = route_sets(app, longer)
    assert declared - served == {("/api/never-mounted", "GET")}, (served - declared, declared - served)


def first_case(root) -> str:
    return load_json(root / "manifests" / "index.json")["cases"][0]["case_id"]


def assert_serves_everything(c: TestClient, root) -> int:
    assert get_checked(c, "/health", "/health", 200) == {"status": "ok"}
    get_checked(c, "/healthz", "/healthz", 200)
    index = get_checked(c, "/api/cases", "/api/cases", 200)
    assert index["cases"]
    get_checked(c, "/api/matrix", "/api/matrix", 200)
    n_artifacts = 0
    for e in index["cases"]:
        m = get_checked(c, f"/api/cases/{e['case_id']}/manifest", "/api/cases/{case_id}/manifest", 200)
        for art in m["artifacts"]:
            if art["format"] == "binary":
                r = c.get(f"/api/artifacts/{art['path']}")
                assert r.status_code == 200 and r.headers["content-type"].startswith("application/octet-stream"), art["path"]
                assert r.content == (root / art["path"]).read_bytes(), art["path"]
            else:
                body = get_checked(c, f"/api/artifacts/{art['path']}", "/api/artifacts/{rel_path}", 200)
                assert body["schema"] == art["schema"], art["path"]
            n_artifacts += 1
    ready = get_checked(c, "/api/readiness", "/api/readiness", 200)
    api = next(e for e in ready["contracts"] if e["id"] == "api")
    assert (api["state"], api["provenance"], api["reason"]) == ("available", "real", None)
    return n_artifacts


def test_responses_match_the_openapi_document(monkeypatch):
    assert assert_serves_everything(client(monkeypatch, DERIVED_ROOTS["bake"]), DERIVED_ROOTS["bake"]) >= 9


def test_swap_fixture_tree_and_bake(monkeypatch):
    for which in ("fixture", "bake"):
        assert assert_serves_everything(client(monkeypatch, DERIVED_ROOTS[which]), DERIVED_ROOTS[which]) >= 3, which


def test_adversarial_503_when_documents_are_absent(monkeypatch, tmp_path):
    c = client(monkeypatch, tmp_path)
    for path, template, reason in (("/api/cases", "/api/cases", UNAVAILABLE_INDEX),
                                   ("/api/cases/trl2d/manifest", "/api/cases/{case_id}/manifest", UNAVAILABLE_INDEX),
                                   ("/api/matrix", "/api/matrix", UNAVAILABLE_MATRIX),
                                   ("/api/readiness", "/api/readiness", UNAVAILABLE_READINESS)):
        body = get_checked(c, path, template, 503)
        assert body == {"detail": {"state": "missing", "reason": reason}}, path
    assert "cases" not in c.get("/api/cases").json()  # never an empty index that looks like data


def test_adversarial_404_bodies_and_nothing_outside_the_root(monkeypatch):
    root = DERIVED_ROOTS["bake"]
    c = client(monkeypatch, root)
    case = first_case(root)
    assert get_checked(c, "/api/cases/NOPE/manifest", "/api/cases/{case_id}/manifest", 404) == {"detail": "unknown case"}
    for bad in ("..%5Cindex", ".hidden", "..", "%2e%2e"):
        r = c.get(f"/api/cases/{bad}/manifest")
        assert r.status_code == 404 and response_errors("/api/cases/{case_id}/manifest", "get", 404, r.json()) == [], bad
    for rel in (f"{case}/nope.json", "../../VERSION", "..%2F..%2FVERSION", "%2e%2e/%2e%2e/package.json",
                "..%5C..%5CVERSION", "manifests/..%2F..%2F..%2FVERSION", "manifests/.gitkeep", "manifests", case,
                "readiness.json.txt", f"{case}/e1e-3/bundle.bin.txt"):
        r = c.get(f"/api/artifacts/{rel}")
        assert r.status_code == 404, rel
        assert r.json() == {"detail": "no such artifact"} or response_errors(
            "/api/artifacts/{rel_path}", "get", 404, r.json()) == [], rel


def test_get_only(monkeypatch):
    c = client(monkeypatch, DERIVED_ROOTS["bake"])
    for method in ("post", "put", "patch", "delete"):
        assert getattr(c, method)("/api/cases").status_code == 405, method
        assert getattr(c, method)("/api/matrix").status_code == 405, method


def test_adversarial_only_documents_a_manifest_names_are_artifacts(monkeypatch):
    """The declared bodies of /api/artifacts are bundles and recovery fixtures (and their binary file): a document that is
    none of them (the readiness, the index, the matrix, a manifest) is a 404; the index read as a case is too."""
    root = DERIVED_ROOTS["bake"]
    c = client(monkeypatch, root)
    case = first_case(root)
    for rel in ("readiness.json", "manifests/index.json", "matrix.json", f"manifests/{case}.json"):
        body = get_checked(c, f"/api/artifacts/{rel}", "/api/artifacts/{rel_path}", 404)
        assert body == {"detail": "no such artifact"}, rel
    body = get_checked(c, "/api/cases/index/manifest", "/api/cases/{case_id}/manifest", 404)
    assert body == {"detail": "unknown case"}


def test_every_document_under_the_root_is_served_as_declared_or_404(monkeypatch):
    """No path under data/derived answers 200 with a body that fails the OpenAPI response schema."""
    root = DERIVED_ROOTS["bake"]
    c = client(monkeypatch, root)
    for p in sorted(root.rglob("*.json")):
        rel = p.relative_to(root).as_posix()
        r = c.get(f"/api/artifacts/{rel}")
        assert r.status_code in (200, 404), rel
        assert response_errors("/api/artifacts/{rel_path}", "get", r.status_code, r.json()) == [], rel
        r = c.get(f"/api/cases/{p.stem}/manifest")
        assert r.status_code in (200, 404), p.stem
        assert response_errors("/api/cases/{case_id}/manifest", "get", r.status_code, r.json()) == [], p.stem


def corrupt_copy(tmp_path, rel: str):
    """A copy of the bake with the document ``rel`` replaced by text that is not JSON."""
    import shutil

    root = tmp_path / "derived"
    shutil.copytree(DERIVED_ROOTS["bake"], root)
    (root / rel).write_text("{not json", encoding="utf-8")
    return root


def unreadable(rel: str) -> dict:
    return {"detail": {"state": "missing", "reason": {"en": f"The document {rel} is unreadable.",
                                                      "es": f"El documento {rel} no se puede leer."}}}


def test_adversarial_an_unreadable_index_is_a_503(monkeypatch, tmp_path):
    case = first_case(DERIVED_ROOTS["bake"])
    c = client(monkeypatch, corrupt_copy(tmp_path, "manifests/index.json"))
    for path, template in (("/api/cases", "/api/cases"), (f"/api/cases/{case}/manifest", "/api/cases/{case_id}/manifest")):
        assert get_checked(c, path, template, 503) == unreadable("manifests/index.json"), path


def test_an_unreadable_manifest_is_a_503(monkeypatch, tmp_path):
    case = first_case(DERIVED_ROOTS["bake"])
    c = client(monkeypatch, corrupt_copy(tmp_path, f"manifests/{case}.json"))
    body = get_checked(c, f"/api/cases/{case}/manifest", "/api/cases/{case_id}/manifest", 503)
    assert body == unreadable(f"manifests/{case}.json")


def test_an_unreadable_artifact_is_a_503(monkeypatch, tmp_path):
    case = first_case(DERIVED_ROOTS["bake"])
    rel = f"{case}/e1e-3/bundle.json"
    c = client(monkeypatch, corrupt_copy(tmp_path, rel))
    assert get_checked(c, f"/api/artifacts/{rel}", "/api/artifacts/{rel_path}", 503) == unreadable(rel)


def test_an_unreadable_readiness_or_matrix_is_a_503(monkeypatch, tmp_path):
    c = client(monkeypatch, corrupt_copy(tmp_path, "readiness.json"))
    assert get_checked(c, "/api/readiness", "/api/readiness", 503) == unreadable("readiness.json")
    c = client(monkeypatch, corrupt_copy(tmp_path / "m", "matrix.json"))
    assert get_checked(c, "/api/matrix", "/api/matrix", 503) == unreadable("matrix.json")


def test_a_binary_a_manifest_names_but_the_disk_lacks_is_a_404(monkeypatch, tmp_path):
    import shutil

    root = tmp_path / "derived"
    shutil.copytree(DERIVED_ROOTS["bake"], root)
    case = first_case(root)
    (root / case / "e1e-3" / "bundle.bin").unlink()
    c = client(monkeypatch, root)
    assert c.get(f"/api/artifacts/{case}/e1e-3/bundle.bin").status_code == 404
