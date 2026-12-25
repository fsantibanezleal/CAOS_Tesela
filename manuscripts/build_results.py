"""Write every table, figure and quoted number of a document from the committed method matrix, the documents beside it
and the records under the data and models roots. Generated files are never edited by hand (manuscripts/README.md).

    python manuscripts/build_results.py --doc tesela-technical-report|...|all [--matrix PATH] [--out-root PATH]

Exit code: 0 every output written; 3 at least one skipped (each named with the source it lacks); 1 the matrix cannot be
read or departs from its contract."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "data-pipeline")]

from pipeline.io import contract  # noqa: E402
from results import figures, report  # noqa: E402
from results.sources import Missing, Sources  # noqa: E402

# the manuscripts' outputs come with the second unit: one module each, added here
DOCS = {"tesela-technical-report": report, "certified-conservative-recovery": None, "bound-targeted-tessellation": None}
REPORT_DOC = "tesela-technical-report"


def target(folder: Path, name: str, kind: str) -> Path:
    if kind == "numbers":
        return folder / "numbers.tex"
    return folder / ("tables" if kind == "table" else "figures") / f"{name}.{'tex' if kind == 'table' else 'pdf'}"


def build(doc: str, src: Sources, out_root: Path, log=print) -> int:
    """Write the outputs of one document; return the number skipped."""
    module = DOCS[doc]
    if module is None:
        log(f"skipped {doc}: its outputs are not in this script yet")
        return 1
    folder = out_root / doc / "generated"
    skipped = 0
    for name, kind, make in module.outputs(src):
        path = target(folder, name, kind)
        try:
            made = make(src)
        except Missing as error:
            stale = path.is_file()
            path.unlink(missing_ok=True)  # an output of an earlier matrix must not stand beside this one
            log(f"skipped {doc}/{name}: missing {error}" + (" (removed the earlier file)" if stale else ""))
            skipped += 1
            continue
        if kind == "figure":
            figures.save(made, path)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(made, encoding="utf-8", newline="\n")
        log(f"wrote {path.relative_to(out_root).as_posix()} ({path.stat().st_size} bytes)")
    return skipped


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--doc", required=True, choices=[*DOCS, "all"])
    parser.add_argument("--matrix", default=str(HERE.parent / "data" / "derived" / "matrix.json"))
    parser.add_argument("--out-root", default=str(HERE))
    args = parser.parse_args(argv)
    try:
        src = Sources(args.matrix)
    except (OSError, ValueError, contract.ContractError) as error:
        print(f"error: the matrix cannot be used: {error}", file=sys.stderr)
        return 1
    names = list(DOCS) if args.doc == "all" else [args.doc]
    skipped = sum(build(name, src, Path(args.out_root)) for name in names)
    return 3 if skipped else 0


if __name__ == "__main__":
    sys.exit(main())
