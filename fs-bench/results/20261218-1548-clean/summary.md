# FS-Bench results

- Machine: Apple M4 Max, 128 GB, macOS 27.0
- Backend: ollama http://localhost:11434 (Ollama 0.40.22)
- Date (UTC): 2026-12-18T12:48:01Z · FS-Bench 0.1.0 · runs per item: 3 · temperature 0.0 · num_ctx 16384

| Model | Code pass % | First-run pass % | Tool calls % | Gen tok/s | Prompt tok/s | Model mem GB | Peak used GB |
|---|---:|---:|---:|---:|---:|---:|---:|
| qwen4:35b-a3b-nvfp4 | 86.1 | 91.7 | 100.0 | 56.7 | 526.8 | 22.88 | 106.82 |
| huihui_ai/qwen3.6-abliterated:35b | 75.0 | 75.0 | 100.0 | 96.1 | 898.4 | 21.41 | 106.8 |
| qwen3.5:35b | 52.8 | 58.3 | 100.0 | 90.5 | 1563.6 | 20.73 | 105.87 |
| qwen-flash-abliterated:iq3_s | 50.0 | 50.0 | 100.0 | 39.1 | 419.8 | 51.35 | 114.71 |
| qwen3.5:9b | 41.7 | 58.3 | 100.0 | 70.6 | 6766.5 | 7.26 | 105.11 |
| tpro-nothink:latest | 41.7 | 41.7 | 100.0 | 10.4 | 134.7 | 35.85 | 107.08 |
| orcarouter/Qwen3.8-Flash-Next-Uncensored:iq3_m | 33.3 | 33.3 | 100.0 | 37.3 | 415.9 | 56.94 | 118.85 |
| lfm3-vl:2b | 13.9 | 16.7 | 83.3 | 201.2 | 14366.8 | 3.08 | 98.68 |

## Pass rate by category (code tasks)

| Model | streaming | surveillance | webrtc |
|---|---:|---:|---:|
| qwen4:35b-a3b-nvfp4 | 91.7 | 100.0 | 73.3 |
| huihui_ai/qwen3.6-abliterated:35b | 75.0 | 66.7 | 80.0 |
| qwen3.5:35b | 58.3 | 66.7 | 40.0 |
| qwen-flash-abliterated:iq3_s | 25.0 | 66.7 | 60.0 |
| qwen3.5:9b | 50.0 | 55.6 | 26.7 |
| tpro-nothink:latest | 50.0 | 66.7 | 20.0 |
| orcarouter/Qwen3.8-Flash-Next-Uncensored:iq3_m | 25.0 | 0.0 | 60.0 |
| lfm3-vl:2b | 8.3 | 33.3 | 6.7 |

## Per task (passed runs / runs)

| Task | qwen4:35b-a3b-nvfp4 | huihui_ai/qwen3.6-abliterated:35b | qwen3.5:35b | qwen-flash-abliterated:iq3_s | qwen3.5:9b | tpro-nothink:latest | orcarouter/Qwen3.8-Flash-Next-Uncensored:iq3_m | lfm3-vl:2b |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| t01_sdp_codecs | 0/3 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| t02_webrtc_interval_quality | 3/3 | 3/3 | 3/3 | 3/3 | 2/3 | 0/3 | 3/3 | 1/3 |
| t03_turn_relay_config | 3/3 | 3/3 | 0/3 | 3/3 | 1/3 | 3/3 | 3/3 | 0/3 |
| t04_hls_master_playlist | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 0/3 |
| t05_hls_media_validate | 2/3 | 3/3 | 1/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| t06_ffmpeg_hls_gop | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| t07_rtsp_reconnect_backoff | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 0/3 | 3/3 |
| t08_onvif_motion_event | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| t09_archive_rotation | 3/3 | 3/3 | 3/3 | 3/3 | 2/3 | 3/3 | 0/3 | 0/3 |
| t10_rtp_sequence_loss | 2/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| t11_av_sync_offset | 3/3 | 3/3 | 3/3 | 3/3 | 1/3 | 0/3 | 3/3 | 0/3 |
| t12_fix_segment_lookup | 3/3 | 3/3 | 3/3 | 0/3 | 3/3 | 3/3 | 0/3 | 1/3 |

Notes: gen tok/s and prompt tok/s are medians over code tasks (Ollama timings when backend=ollama). Model mem = size reported by Ollama for the loaded model; peak used = system memory in use (active + wired + compressed) during requests. Errors: qwen4:35b-a3b-nvfp4=2, qwen3.5:35b=5, qwen3.5:9b=1.
