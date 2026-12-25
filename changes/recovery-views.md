- The browser runs the certified recovery itself at the tolerance on the region integrals the reader picks in the rail
  (0.3, 0.1, 0.03, 0.01 or 0.003 of eps times the region weight, `?tol=`); at the published 0.01 it equals the engine's
  answer bit for bit and says so, and at any other it takes the conserving offset nearest to the encoder's own, without a
  bit figure.
- The Certify view shows the region integral error of each of the K offsets against the tolerance band and the errors of
  the region's values at the offset scrubbed; the patch view shows the prediction, the codes and offset and the two
  integrals; the story shows the offsets of the selected region.
- The rate-distortion view measures distortion by the largest error, the weighted relative L2 error or the share of the
  wavenumbers kept within 1 %, and marks the last wavenumber kept in the spectrum panel.
- The Benchmark page shows what a tighter integral costs, per case and method, from `tolerance.json`, with a table of the
  same numbers, and each cell of the method table adds the weighted L2 error and the spectrum kept.
- The recovery check of the web counts a value that is not a number as an infinite error (it was read as an error of zero), refuses a
  field of another size than its truth, and the projection refuses targets of more than one functional per region. The node runner
  of the browser platform checks the SHA-256 of each input.
