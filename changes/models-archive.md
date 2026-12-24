- New command `run.py pack-models`: one zip of the trained weights the checkpoint manifests name, with a listing and the
  dataset licences; the same weights give the same bytes with the same Python and zlib, and a missing or different file
  stops it.
- New command `run.py fetch-models`: installs the trained weights from such an archive (a path or a URL) into the models
  root, each file only after its size and SHA-256 match its manifest. The default download is set with the release.
