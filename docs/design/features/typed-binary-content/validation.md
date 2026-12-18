# Adversarial validation

| requirement | adversarial check | gate |
|---|---|---|
| TBC-001 | Track an 8192-byte all-zero file for each declared primitive suffix; run the real command in the planted repository and require success. | `tests/adversarial/test_typed_binary_content.py::test_actual_guard_skips_all_zero_typed_numeric_buffer` |
| TBC-002 | Plant NUL inside ordinary text and require the original file, line, column and code-point refusal. | `tests/adversarial/test_content_control_characters.py::test_a_nul_in_a_text_file_fails` |
