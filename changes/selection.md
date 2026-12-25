- The parameters of the tuned rows are chosen for the seven cases with validation fields, on up to sixteen fields each and at each
  bound apart (`data-pipeline/config/selection.json`, schema `tesela.selection/v2`, every candidate with its rate and the hash of the
  split it was measured on). A value chosen on another split, with another engine version or among other candidates is refused.
- An export refuses records of another engine version and records of a row that ran with other values than the selection holds, and
  it does not carry the cases of a matrix that another version wrote.
- On a mesh, the order in which SZ3 and ZFP receive the values (a space-filling curve or the order of the file) is chosen the same way.
- Wider grids of candidates: patches of 4 for the Legendre and principal-component coders, and 64 shapes for the shape codebook.
