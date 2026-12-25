# Framework card, `constriction`

## What and why

[`constriction`](https://bamler-lab.github.io/constriction/) is an entropy-coding library with asymmetric numeral system (ANS) and range coders over explicit probability models. It was chosen over a hand-written arithmetic coder because a reviewed library exists, and a coder is the place where a small mistake silently corrupts data. Every error-bounded method in the ladder ends with a stream of small integers (residual bin indices or tokens), and their cost in bits is what a comparison between methods measures, so the coder has to be exact and the same for all of them.

## Install

Pin: `constriction==0.5.0`.

```bash
pip install constriction==0.5.0
```

## Usage

A static categorical model and an ANS coder; ANS is a stack, so the symbols are encoded in reverse to be decoded in order.

```python
import constriction
import numpy as np

symbols = np.array([0, 0, 1, 0, 2, 0, 0, 1], dtype=np.int32)
counts = np.bincount(symbols)
model = constriction.stream.model.Categorical(counts / counts.sum(), perfect=False)

coder = constriction.stream.stack.AnsCoder()
coder.encode_reverse(symbols, model)
words = coder.get_compressed()

decoded = constriction.stream.stack.AnsCoder(words).decode(model, symbols.size)
print("words:", words.size, "exact:", bool(np.array_equal(decoded, symbols)))
```

Output: `words: 1 exact: True`.

## Applying it here

The engine (`teselado.entropy`) codes integer streams with a static model and an ANS coder: it writes the number of distinct symbols, the alphabet and a count per symbol as variable-length integers, followed by the compressed words. The counts are part of the description, so the rate that a result record reports includes the cost of the model, not only the payload. This is the stage that turns the residual indices of the predictive codecs and the tokens of the learned ones into the bytes of a description, and the decoder reads the same bytes, so the decode a reader would run is the one that is measured.

The description container and its contract are listed in the [contract catalog](../../contracts/catalog.md).

## Caveats and licence

- Licence: `MIT OR Apache-2.0 OR BSL-1.0` (your choice), as the package metadata states.
- A static model pays for the symbol table in every stream; for very short streams, as on a small field, that overhead can dominate the payload.
- The engine and the snippet build the categorical model with `perfect=False`; encoder and decoder must build the same model from the same counts.
- The library is a compiled extension, so an unsupported platform has to build it from source.
- The empirical entropy of a stream is not the size written: the stored table and the last word add to it.
