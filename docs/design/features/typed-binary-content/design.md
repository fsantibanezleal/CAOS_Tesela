# Declared binary formats

The existing guard already excludes known binary formats before decoding. Extend that exact set with explicit primitive numerical-buffer suffixes. Do not infer binary status from the presence of NUL: that would hide precisely the text corruption the guard must detect. Do not add a product allowlist, inspect array values or rewrite bytes. Actual Git-tracked zero-buffer controls exercise the complete command, alongside the existing text control adversaries.
