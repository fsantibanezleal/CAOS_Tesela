- The pipeline runs the teselado engine 0.1.4. The certified recovery keeps the region integrals with one offset of the
  quantizer per region, with no projection at decode, and the projection stays as a row of its own.
- New rows: the certified recovery by projection, the running budget of the region error, the exact restore, and two
  ablations of the offset choice. Lorenzo, SZ3 and ZFP now run on every case, SPERR on regular and latitude-longitude
  grids.
- The rate criteria of the certified recovery are read on every case and bound, not as one median over all of them.
- New tolerance sweep (`run.py tolerance`, `data/derived/tolerance.json`, `/api/tolerance`): what a tighter or looser
  integral costs with each way of holding it.
- Contracts: result-record 3.0.0, method-matrix 3.0.0, recovery-fixture 2.0.0, case-bundle 2.0.0, tolerance-sweep
  1.0.0, description 1.2.0, API 2.1.0. The committed bake of the first build does not satisfy the new major versions
  until the full bake replaces it.
- The browser decodes the offset mechanism with the same float64 operations as the engine
  (`frontend/src/engine/offsets.ts`).
