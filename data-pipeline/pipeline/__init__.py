"""pipeline, the offline engine of Tesela (ADR-0057): ingest the public datasets, preprocess the held-out fields, measure every
method at every bound with the `teselado` codecs, and export the matrix, the bundles and the recovery fixtures the site reads.

The staged pipeline, the lane gate, the manifests and the readiness document are the product template's frozen base; the
cases, the methods, the datasets and the stages are Tesela's own. Run it by path: ``python data-pipeline/run.py``.
"""

from pathlib import Path

# VERSION at the repository root is the only place the version is written (T4); every manifest records it.
__version__ = (Path(__file__).resolve().parents[2] / "VERSION").read_text(encoding="utf-8").strip()
