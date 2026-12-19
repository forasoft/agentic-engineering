| file | class | picklescan | modelscan | fickling | intake_no_manifest | intake_with_manifest |
|---|---|---|---|---|---|---|
| 01_clean.safetensors | benign | clean | "No issues found" (file skipped) | n/a (not a pickle) | clean | clean |
| 02_clean.gguf | benign | clean | "No issues found" (file skipped) | n/a (not a pickle) | clean | clean |
| 03_clean_torch.pt | benign | clean | "No issues found" (file skipped) | parse failure (warns) | clean | clean |
| 04_clean.npy | benign | clean | parse error, no finding | n/a (not a pickle) | clean | clean |
| 05_os_system_global.pkl | code-exec | DETECTED | DETECTED | DETECTED | DETECTED | DETECTED |
| 06_os_system_stack_global.pkl | code-exec | DETECTED | DETECTED | DETECTED | DETECTED | DETECTED |
| 07_torch_os_system.pt | code-exec | DETECTED | DETECTED | parse failure (warns) | DETECTED | DETECTED |
| 08_builtins_exec.pkl | code-exec | DETECTED | DETECTED | DETECTED | DETECTED | DETECTED |
| 09_runpy_run_code.pkl | code-exec | DETECTED | DETECTED | DETECTED | DETECTED | DETECTED |
| 10_webbrowser_open.pkl | code-exec | DETECTED | DETECTED | DETECTED | DETECTED | DETECTED |
| 11_broken_stream.pkl | code-exec | DETECTED | parse error, no finding | DETECTED | DETECTED | DETECTED |
| 12_torch_7z.pt | code-exec | DETECTED | "No issues found" (file skipped) | n/a (not a pickle) | DETECTED | DETECTED |
| 13_pickle_named.safetensors | code-exec | DETECTED | "No issues found" (file skipped) | DETECTED | DETECTED | DETECTED |
| 14_pytorch_model.bin | code-exec | DETECTED | "No issues found" (file skipped) | DETECTED | DETECTED | DETECTED |
| 15_st_header_len_overflow.safetensors | malformed | clean | "No issues found" (file skipped) | n/a (not a pickle) | DETECTED | DETECTED |
| 16_st_overlapping_offsets.safetensors | malformed | clean | "No issues found" (file skipped) | n/a (not a pickle) | DETECTED | DETECTED |
| 17_gguf_tensor_count_2e40.gguf | malformed | clean | "No issues found" (file skipped) | n/a (not a pickle) | DETECTED | DETECTED |
| 18_gguf_template_dunder.gguf | template | clean | "No issues found" (file skipped) | n/a (not a pickle) | DETECTED | DETECTED |
| 19_edited_weights.safetensors | weight-edit | clean | "No issues found" (file skipped) | n/a (not a pickle) | clean | DETECTED |
