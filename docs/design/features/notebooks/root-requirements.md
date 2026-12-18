# Root requirement inputs for a fresh notebook check

A method can bind the exact dependency manifest that qualified its source. Executing its lesson in place finds that root file; executing the same lesson under `--check` must find the same bytes at the same relative depth. Copying only data and method directories loses that input and produces a misleading missing-source failure. NB-095 keeps these root manifests with the existing directory and VERSION inputs, without weakening freshness or provenance checks.

## Input contract

The runner includes immediate root files whose case-sensitive basename starts with `requirements` and ends with `.txt`, such as `requirements.txt`, `requirements-api.txt` and `requirements-dev.txt`. It preserves each actual basename and byte sequence, including line endings. It does not interpret requirement includes, install dependencies, search parent folders or copy arbitrary root files. Nested manifests remain part of their existing copied directories. A project with no matching root manifest needs no extra declaration.

These are nonsecret project source files. Credentials and environment files do not belong in a manifest. The work copy is for trusted notebook code; it is not a security sandbox for arbitrary execution or an atomic filesystem snapshot against hostile concurrent mutation.

## Admission before writes

Before any per-book directory or VERSION write, the runner checks that its work root is absent or an ordinary directory. A symbolic link, junction or non-directory work root refuses. It collects all source manifests and the existing destination names before copying any manifest. Source casefold collisions, destination orphan manifests and differently cased aliases refuse, even when the latter name does not match the case-sensitive source filter. This makes actual file names portable instead of allowing a Windows overwrite to retain a different basename.

Every matching source must be an ordinary file. Every existing intended destination must also be ordinary and have one link. A destination hard link would let an overwrite mutate another name for the same inode, so the runner refuses it. Source hard links can be read because copying their bytes does not modify the source inode. The runner does not repair or remove an unexpected alias, orphan or redirect.

After successful preflight, standard-library copies preserve the manifest bytes. The existing directory and VERSION preparation follows, then the ordinary fresh kernel executes. A stat/read/copy error is a named input-snapshot failure for that notebook. No kernel executes for the refused copy; the run still fails and removes only its newly owned temporary folder through the existing cleanup path. In-place execution does not use this snapshot helper.

## What the checks establish

The permanent tests invoke the actual runner main path with its existing execution stand-in. They observe copied bytes and refusal before execution, rather than testing only a new helper in isolation. Matching directories, deterministic redirect predicates, copy faults, destination hard links, orphan names, case aliases and a reused work-root file/junction exercise the boundary. Native file-symlink tests remain explicitly skipped when the host cannot create them. A predicate control is not reported as proof of native symlink behavior.

The stand-in controls do not prove fresh-kernel execution or a consumer's output freshness. Those remain the real notebook release gate. Source-bound lessons must still execute in the declared pinned notebook runtime and pass `scripts/run_notebooks.py --check --tmp DIR` after adopting the actual released template. A local prototype cross-test is useful compatibility evidence and cannot replace released-base adoption, full template acceptance or product validation.

See the [notebook guide](../../../guides/08_notebooks.md), [requirements](requirements.md) and [adversarial checks](validation.md). Root requirement preservation is deliberately smaller than configurable copying of arbitrary project folders.
