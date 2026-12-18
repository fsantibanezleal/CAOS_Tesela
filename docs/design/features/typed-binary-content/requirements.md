# Typed numerical buffers in content controls

Issue #195. Raw typed buffers may contain only bytes that also decode as UTF-8. Their declared binary representation, rather than accidental successful decoding, determines whether prose controls apply. No buffer or checkpoint bytes change.

| ID | Requirement | Gate |
|---|---|---|
| TBC-001 | WHEN a tracked raw numerical buffer has an explicit f64, f32, i64, i32, u64, u32, u16 or u8 suffix, THE content guard SHALL treat it as binary even when every byte is zero and decodes as UTF-8. | `tests/adversarial/test_typed_binary_content.py::test_actual_guard_skips_all_zero_typed_numeric_buffer` |
| TBC-002 | WHEN a tracked text document contains a NUL or another forbidden control character, THE guard SHALL continue to refuse it regardless of typed binary buffer support. | `tests/adversarial/test_content_control_characters.py::test_a_nul_in_a_text_file_fails` |
