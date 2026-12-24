- Trained models stay current across engine releases that do not change the training: the train and infer stages compare
  the engine's training fingerprint per codec (`teselado.training_abi`), not its version. A manifest without the field is
  current from the release that set the fingerprint on (0.1.1; 0.1.3 for the set-field).
- Engine teselado 0.1.3: the certified recovery chooses a grid offset per region, six projection shares, the
  tessellation's tree guard, and the set-field scaled by the RMS of its deviations.
- Tokenizer contract 1.2.0: optional `engine.training_abi` and `training.restarts`; the row is real.
- Result record 1.3.0: optional `guard`, the tree the tree guard kept, with the payload bits of every candidate.
- Two ablation rows: certified recovery without grid offsets, and the tessellation without the tree guard.
- A fit that never leaves its initial output is fitted again with the next seed, at most twice; after that the model is
  logged `stuck`, nothing is released and the job exits non-zero.
