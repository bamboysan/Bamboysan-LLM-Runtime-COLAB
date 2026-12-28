# Changelog

All notable changes to **Bamboysan LLM Runtime COLAB** are documented in this file.

## 2026-12-28 -- Streamlined Open WebUI & Dual Mode Focus (LibreChat Removal + Initial Admin Signup Fix)

### Changed
- **Removed LibreChat & MongoDB Stack**: Retired the legacy LibreChat, Node.js build cache, MongoDB (`mongod`/`pymongo`), and Markdown/JSON export code paths (archived at Git tag `legacy-librechat`) along with `docs/LIBRECHAT_GUIDE.md` so the runtime focuses 100% on fast, zero-build Open WebUI and authenticated API serving.
- **Simplified Cell 2 to 3 Service Modes & 5 Focused Sections (18 `#@param` Fields)**: Streamlined `SELECT_SERVICE` to `URL Tunnel (API Only)`, `Open WebUI (Chat + Thinking UI)`, and `Dual Mode (API Tunnel + Open WebUI)` (retaining graceful legacy `"URL Tunnel"` fallback), removing 7 LibreChat-only form inputs and keeping Cell 2 crisp and fast to configure.
- **Synchronized Docs, Issue Templates, Policies & Validation**: Updated `README.md`, `docs/OPENWEBUI_GUIDE.md`, `docs/API_USAGE.md`, `docs/CLOUDFLARE_TUNNEL.md`, `SECURITY.md`, `CONTRIBUTING.md`, `.github/ISSUE_TEMPLATE/bug_report.yml`, and `scripts/validate_notebook.py` with strict forbidden-remnant checks.

### Fixed
- **Open WebUI First-Boot Admin Registration (`ENABLE_INITIAL_ADMIN_SIGNUP=true`)**: Explicitly set `"ENABLE_INITIAL_ADMIN_SIGNUP": "true"` alongside `"ENABLE_SIGNUP"` and `"ENABLE_PERSISTENT_CONFIG": "false"` in `build_openwebui_env()`, ensuring initial Admin account creation always succeeds on a fresh empty `webui.db` even when `ALLOW_PUBLIC_REGISTRATION = False` while keeping subsequent public signups blocked.

## 2026-12-28 -- Open WebUI, Dual Mode, Modular `src/` Bundler & 4 Audited Bug Fixes

### Added
- **Isolated Open WebUI Virtual Environment (`/content/openwebui_venv`)**: Installed and launched `open-webui` inside a dedicated venv (preferring `uv` with automatic `python -m venv` + `pip` fallback and optional Drive wheel cache) to prevent package conflicts with Colab's preinstalled Python libraries.
- **Rate-Limit-Exempt Internal Gateway Channel (`GATEWAY_INTERNAL_KEY` / `"webui-internal"`)**: Generated a fresh per-session internal key for Open WebUI and LibreChat that authenticates via `hmac.compare_digest`, bypasses `RATE_LIMIT_RPM` so UI traffic never consumes external API quota in Dual Mode, and logs separately under `"webui-internal"` in `gateway_usage.json` and Cell 3.
- **Beginner-First Colab Form Layout**: Reordered Cell 1 (`Models & Quick Setup` -> `Performance & Reasoning Mode` -> `Custom Sampling` -> `Storage, Server & Advanced Options`) and separated Cell 2 `Shared Web UI Settings` from `LibreChat-Only Settings` while keeping all `#@param` variable names and defaults identical.
- **Open WebUI Integration (`OPENWEBUI_PORT = 8080`)**: Added lightweight Open WebUI hosting with native collapsible `<think>` reasoning bubbles, `ENABLE_PERSISTENT_CONFIG=false` (preventing stale cached config after Drive SQLite restores), admin-first registration (`ALLOW_PUBLIC_REGISTRATION` -> `ENABLE_SIGNUP`), persistent `WEBUI_SECRET_KEY`, local NVMe SQLite execution avoiding Drive FUSE locks, and 2-generation online `sqlite3.backup()` rotation (`openwebui_backup*.tar.zst`) inspected by Cell 3.
- **Simultaneous Dual Mode (API Tunnel + Open WebUI / LibreChat)**: Expanded `SELECT_SERVICE` to 5 modes (`URL Tunnel (API Only)`, `Open WebUI (Fast Chat + Thinking UI)`, `LibreChat Web UI (Enterprise + MongoDB)`, `Dual Mode (API Tunnel + Open WebUI)`, `Dual Mode (API Tunnel + LibreChat)`), with independent Tunnel Watchdog auto-reconnect for both endpoints and graceful single-domain tunnel splitting (Cloudflare Named Tunnel / Ngrok on Web UI + free TryCloudflare/`localhost.run` companion for API).
- **API Key Output Masking (`MASK_API_KEY_IN_OUTPUT`)**: Added Cell 2 toggle to mask raw API keys (`sk-2dfb...0aeb`) in report tables and cURL/SDK/JSON copy snippets for safe demos and screenshots while displaying the Drive key file path.
- **Modular `src/colab_runtime/` + Deterministic `.ipynb` Bundler**: Extracted all 4 cells into `src/colab_runtime/{cell0_overview.md,cell1_engine.py,cell2_gateway.py,cell3_diagnostics.py}`, added `scripts/build_notebook.py` with `--check` drift detection, and enforced `--check` in `.github/workflows/validate.yml` and `scripts/validate_notebook.py`.
- **Open-Source Community Documentation**: Added Mermaid request-flow architecture diagram, Feature Comparison table, UltronForge ecosystem link, and contributor workflow in `README.md`; upgraded streaming-first IDE presets in `docs/API_USAGE.md`; and added `docs/OPENWEBUI_GUIDE.md`.

### Fixed
- **Unified Gateway Routing for Web UIs (Bug #1)**: Cell 2 now always starts the lightweight API Gateway on `127.0.0.1:11435` and wires both LibreChat (`http://127.0.0.1:11435/v1/`) and Open WebUI (`http://127.0.0.1:11435/v1`) through it, ensuring `THINKING_MODE` and unified usage metrics apply consistently across API clients and Web UIs instead of bypassing to port `11434`.
- **3-Stage HTTP 400 Fallback on `/v1/chat/completions` (Bug #2)**: Added `build_thinking_candidates()` so the Gateway tries `think + chat_template_kwargs.enable_thinking` -> `think`-only (without `chat_template_kwargs`) -> unmodified original body on HTTP `400`, preventing Ollama rejections of `chat_template_kwargs` from silently dropping `think`.
- **Legacy Preset Upgrade Migration (Bug #3)**: Enhanced `load_sampling_overridden_models()` to automatically migrate older state files containing legacy `parameter_preset` (without `sampling_overridden_models`) by seeding recorded installed/active/session model tags so switching to `Model Default (Native)` strips stale legacy overrides on the first run.
- **Clearing `SYSTEM_PROMPT` & Proportional Hybrid KV Cap (Bug #4)**: Added `system_prompt_overridden_models` tracking so clearing `SYSTEM_PROMPT = ""` detects stale `SYSTEM` blocks in `parameters_already_match()` and strips them via `strip_system_directives()` while preserving `TEMPLATE` and `ADAPTER`; replaced the fixed `2.5 GiB` hybrid CPU-offload KV threshold in `resolve_num_ctx()` with `min(2.5 GiB, 15% GPU VRAM)` so 15 GB T4 GPUs safely pick `16384` while L4/A100/H100 pick `32768`.

## 2026-12-28 -- Native Parameter Mode, Thinking Pass-Through, Hybrid-Aware Auto Context & Dual-TTFT Benchmark

### Added
- **`THINKING_MODE` Pass-Through (Cell 1 + Cell 2 API Gateway)**: Added `THINKING_MODE` (`Auto (Model Default)`, `Thinking ON (Full Reasoning)`, `Thinking OFF (Fast Direct)`) in Cell 1, persisted to state JSON and passed via `GATEWAY_THINKING_MODE` to Cell 2's API Gateway. Injects default `"think"` on `/api/chat` and `/api/generate` and `"think"` + `"chat_template_kwargs.enable_thinking"` on `/v1/chat/completions` without overwriting explicit client overrides (`think`, `reasoning_effort`, `enable_thinking`), retries once unmodified on HTTP `400` for non-thinking models, and preserves `reasoning_content`/`thinking` across streaming SSE and JSON responses.
- **Hybrid-Attention-Aware `Auto (Fit VRAM)` Context Sizing**: Made `DEFAULT_CONTEXT_LENGTH = "Auto (Fit VRAM)"` the default in Cell 1 while retaining `Default` (full native) and fixed tiers. Upgraded `estimate_kv_cache_bytes()` to recognize per-layer `head_count_kv` arrays (with `0` for linear/SSM layers), `full_attention_interval`, and `sliding_window` architectures, picking the largest candidate tier fitting 90% GPU VRAM (minimum `8192` when native context allows) and keeping CPU-offloaded hybrid models at a balanced `32768`/`16384` tier to maximize GPU weight residency.
- **Manual Penalty Sliders (`PRESENCE_PENALTY` & `FREQUENCY_PENALTY`)**: Added `presence_penalty` and `frequency_penalty` sliders (`0.0` to `2.0`, step `0.05`) for `Custom (Manual)` mode.
- **Categorized API Gateway Error Metrics & Streaming Timeout Guidance**: Extended `gateway_usage.json` and Cell 3's usage metrics table with `err_4xx` (`400`-`498` excluding `429`), `err_5xx`, `err_disconnect` (`499`), and `rate_limited_429` (backward-compatible with older Drive metrics files), updated Cell 2 cURL/SDK snippets to use `stream: true`, and added explicit TryCloudflare/Cloudflare ~100s idle timeout guidance.
- **Warm-Up & Dual-TTFT Benchmark (Cell 3)**: Added `BENCHMARK_THINKING` (`Auto (Follow Cell 1)`, `Thinking ON`, `Thinking OFF`), a non-timed warm-up request (`num_predict: 1`, `keep_alive: -1`) before measurement, separate `TTFT (First Token / Thinking)` and `TTFT (First Answer)` reporting, and thinking-budget exhaustion warnings.

### Changed
- **Replaced Hardcoded Sampling Presets with `PARAMETER_MODE`**: Removed `Coding Agent` and `Chat Bot` hardcoded presets in favor of `Model Default (Native)` (default, injecting only runtime keys `num_ctx`/`num_gpu`/`num_batch`/`num_thread`/`num_predict` plus optional `SYSTEM_PROMPT`) and `Custom (Manual)` (neutral defaults: `temp=0.7`, `top_p=0.9`, `top_k=40`, `min_p=0.0`, `repeat_penalty=1.0`, `repeat_last_n=64`). Switching back from `Custom (Manual)` or legacy presets to `Model Default (Native)` cleanly strips prior sampling overrides while preserving `TEMPLATE` and `ADAPTER`.
- **Removed Forced `temperature=0.0` from Cell 3 Benchmark**: Benchmarks now evaluate models with their true configured/native sampling parameters.

## 2026-12-27 -- Zero-Copy GGUF Import, Skip-If-Installed Re-Runs & Fast Parameter Updates

### Added
- **Zero-Copy GGUF Registration (`_register_gguf_zerocopy`)**: When importing single-file, merged-sharded, direct-URL, or local GGUF models onto local NVMe storage, Cell 1 now places the file directly into Ollama's `blobs/sha256-<digest>` directory via atomic rename (`os.replace`) or hardlink (`os.link`), verifies live visibility via `HEAD /api/blobs`, and registers via `POST /api/create` (`using existing layer`) with automatic rollback and CLI fallback. For single Hugging Face GGUF files, the Hub's Git LFS/Xet `sha256` metadata is reused directly to skip local re-hashing entirely, cutting peak registration disk space from 2x to 1x.
- **Higher Multi-Shard Download Concurrency**: Enabled `max_workers=16` on `snapshot_download()` for faster multi-part GGUF shard and Safetensors downloads.

### Fixed
- **Prevented Full Re-Download on Cell 1 Re-Runs**: Added 3-layer skip-if-installed detection (`MODEL_ALIAS`, persisted `source_tag_map` in local state + Drive `installed_models.json`, and pre-download tag prediction across Ollama registry, Hugging Face single/sharded GGUF, Hugging Face Safetensors, direct `.gguf` URLs, and local/Drive models) so changing `DEFAULT_CONTEXT_LENGTH` or parameter presets and re-running Cell 1 reuses already-installed models instead of re-downloading weights from scratch.
- **Eliminated Weight Blob Re-Hashing on Parameter Changes**: Updated `apply_inference_parameters()` to skip `ollama create` completely (`parameters_already_match`) when all parameters already match, and to use fast in-place `FROM <model_tag>` manifests (~1 second, reusing blob digests directly) whenever updating context length or sampling presets, falling back to full `ollama show --modelfile` rewriting only when stripping an old `num_ctx` or if the fast path fails.
- **Accidental GFM Strikethrough in Cell 1 Form Description**: Replaced paired tilde characters (`~50% ... (~75%)`) in the `KV_CACHE_TYPE` form description with plain wording (`about 50%` / `(about 75%)`) and added an automated regression check forbidding accidental double-tilde strikethroughs in markdown lines.
- **Compact `ollama create` Progress Output (No Spinner/Percentage Flood)**: Fixed `_run_ollama_create_stream()` regex (`\b(\d{1,3})%` instead of trailing `\b` after `%`), added `_clean_ollama_stream_segments()` to split ANSI cursor-redraw and Braille spinner (`\u2800-\u28ff`) frames, deduplicated repeated stage lines, shortened `sha256` hashes to 12 characters, and added newline flushes after Hugging Face download progress bars.

### Changed
- **Live Progress for GGUF Imports & Shard Merges**: Extracted `_run_ollama_create_stream()` for `register_gguf()` and `register_safetensors_dir()` and streamed `llama-gguf-split --merge` output so model imports display live progress milestones instead of waiting silently.
- **Skip Unnecessary Ollama Restarts**: `install_and_start_ollama()` now keeps the active `ollama serve` process running (preserving warm models in VRAM) when `ollama_alive()` is True and `ollama_env` matches the current form settings.
- **Model-Agnostic Clean Defaults**: Replaced the remaining fallback placeholder tag in Cell 2 LibreChat config with generic `"model:latest"` and enforced validation checks ensuring zero stray model names or links in notebooks.

## 2026-12-18 -- Performance Optimization & Resilience Hardening

### Changed
- **Default `KV_CACHE_TYPE = q8_0` with Flash Attention Auto-Guard**: Switched default KV cache quantization from `f16` to `q8_0` (~50% KV cache VRAM reduction for long native contexts, keeping more model layers on GPU) and automatically enforced `OLLAMA_FLASH_ATTENTION=1` whenever `KV_CACHE_TYPE != f16`.
- **Automatic Physical-Core `num_thread` Tuning**: Added `detect_physical_cpu_cores()` in Cell 1 and embedded `PARAMETER num_thread` automatically to prevent hyperthread memory-bandwidth contention during hybrid CPU/GPU offloading (such as large MoE/N-gram models).
- **Non-Blocking API Gateway & Local NVMe Live Logs**: Moved live service logs (`ollama_server.log`, `gateway_access.log`, `gateway_server.log`, `librechat_server.log`, `mongodb.log`, `runtime_heartbeat.log`) from Google Drive FUSE to local NVMe (`/content/runtime_logs/`), offloaded periodic Drive metrics flushing to `asyncio.to_thread(save_metrics)`, tuned `TCPConnector(limit=0, keepalive_timeout=60)`, and skipped body reads on `GET`/`HEAD` requests. Cell 3 automatically inspects local NVMe logs first with Drive fallback.
- **Lazy Dependency Installation (`ensure_pip_packages`)**: Checked `importlib.util.find_spec` before calling `pip install` in Cells 1 and 2, accelerating repeat cell executions by 10-25 seconds.

### Fixed
- **Protected Base Model Registration on Optional `mmproj`/`LoRA` Download Failures**: Wrapped optional auxiliary downloads in `download_optional_aux_ggufs()` in separate `try/except` blocks so transient network failures never discard a downloaded/merged base model.
- **Staged Auxiliary Fallback in `register_gguf()`**: When both `mmproj` and `LoRA` are enabled and `ollama create` rejects the combination, Cell 1 now retries progressively (`mmproj` only -> `LoRA` only -> base model only) instead of dropping both immediately.
- **Broadened Mid-Stream Disconnect Handling**: Replaced `except ConnectionResetError:` with `except ConnectionError:` in `GATEWAY_CODE` so `BrokenPipeError` and `ConnectionAbortedError` record cleanly as HTTP `499`.

## 2026-12-15 -- Optional mmproj/LoRA Toggles, Cleaner VRAM Notes & README Refresh

### Added
- **CI Matrix & Community Standards**: Updated `.github/workflows/validate.yml` to Node 24 actions (`actions/checkout@v7`, `actions/setup-python@v7`) with Python `3.11` and `3.13` test matrix, added Issue and PR templates under `.github/`, and added Coding Agent & IDE integration examples (Cline/Roo Code, Continue, OpenCode, Aider) to `docs/API_USAGE.md`.
- **Optional Vision (`mmproj`) & LoRA Adapter Toggles**: Added `INCLUDE_MMPROJ_VISION` and `INCLUDE_LORA_ADAPTER` checkboxes (default `False`) in Cell 1 Section 5. When enabled, Cell 1 downloads matching auxiliary `mmproj*.gguf` (`FROM <mmproj>`) and/or `*-lora-*.gguf` (`ADAPTER <lora>`) files from Hugging Face and attaches them during `ollama create`, with automatic fallback to base-model-only registration if Ollama rejects the auxiliary file.
- **GitHub README Badges & Tables**: Upgraded `README.md` with Colab/CI/License/Engine/API badges, model ingestion cheat sheet, parameter presets comparison table, and tunnel providers comparison table.

### Changed
- **Removed Generic VRAM Boilerplate Advice**: Updated `_build_vram_recommendation` so weights exceeding GPU VRAM no longer emit generic template advice (e.g. suggesting `Q4_K_M` even when the user already selected a smaller quant or sparse N-gram MoE model); recommendations now appear only when concrete KV cache or context adjustments can make the model fit.

## 2026-12-13 -- Hugging Face Quantization Inspector

### Added
- **On-Demand Hugging Face Quantization Listing (`INSPECT_HF_QUANTIZATIONS`)**: Added an optional checkbox in Cell 1 Section 5 that inspects Hugging Face repositories without downloading, printing all available single-file and sharded GGUF quantizations (or Safetensors totals) sorted by size with shard counts, total GB, GPU VRAM fit estimates (`GPU FIT`, `TIGHT VRAM`, `HYBRID / CPU OFFLOAD`), and copy-ready `hf.co/owner/repo:<quant>` references.
- **Automatic Suggestions on Mismatched Quantization Tags**: When a requested quantization tag is not found in a Hugging Face GGUF repository during normal download mode, Cell 1 automatically displays the valid available quantizations in that repository.

## 2026-12-13 -- Sharded Multi-File GGUF Auto-Merge & LoRA Filter

### Added
- **Automatic Sharded Multi-File GGUF Download & Merge**: When a Hugging Face repository (or local path) contains split GGUF shards (`*-00001-of-0000N.gguf` .. `*-0000N-of-0000N.gguf`), Cell 1 automatically discovers all shard parts, verifies total NVMe disk space, downloads all shards via `snapshot_download`, downloads the prebuilt CPU `llama-gguf-split` binary from `ggml-org/llama.cpp` releases, merges shards into a single GGUF (`--merge`), immediately deletes raw shard files to keep peak disk usage near 2x, and imports the merged model into Ollama.
- **Auxiliary GGUF Trap Filtering (`NON_BASE_GGUF_REGEX`)**: Automatically excludes auxiliary `LoRA`, `adapter`, `mmproj`, `projector`, and `draft` GGUF files from base model auto-selection and inspects Hugging Face repo files before attempting native `ollama pull hf.co/...` so `:latest` cannot accidentally pull a small LoRA adapter instead of the main sharded model.
- **Expanded Quantization Pattern Support**: Added support for newer `TQ*` and `MXFP4`/`MXFP4_MOE` GGUF quantization tags.

## 2026-12-13 -- Hugging Face Safetensors Import Support

### Added
- **Automatic Hugging Face Safetensors Import**: When a Hugging Face repository does not contain `.gguf` files (or when a direct `.safetensors` file URL or local Safetensors folder is provided), Cell 1 automatically detects `config.json` + top-level `*.safetensors` + tokenizer files, filters out duplicate `consolidated.safetensors` weights and non-weight subdirectories (`original/`, `onnx/`), checks NVMe disk space upfront, downloads via `snapshot_download`, and imports into Ollama via `ollama create`.
- **Optional On-the-Fly Quantization Suffix**: Safetensors repos import native weights by default (preserving no forced quantization dropdown), while explicitly appending a supported suffix (e.g. `hf.co/org/model:Q4_K_M` or `:Q8_0`) passes `--quantize` to `ollama create`.
- **LoRA Adapter & Pre-Quantized Safetensors Diagnostics**: Detects standalone LoRA adapter repos (`adapter_config.json` without `config.json`) and warns when `quantization_config` (AWQ/GPTQ/etc.) is declared in `config.json`.

### Fixed
- **Dual Disk-Space Checks (`STORE_MODELS_IN_DRIVE = True`)**: Cell 1 now checks both the temporary local NVMe cache (`/content/temp_gguf_cache`) and destination storage before downloading GGUF or Safetensors repositories.
- **Safetensors Pattern Escaping & Branch Revisions**: Escaped `fnmatch` metacharacters (`glob.escape`) in `snapshot_download(..., allow_patterns=...)` and preserved non-`main` Hugging Face `/tree/<branch>` revisions.
- **Strict `localhost.run` Address Parsing**: Rejected JSON `status: fail/error` payloads and non-domain values (such as `0.0.0.0` or bare port strings) in `extract_localhost_run_url`.
- **Corrupted State & Key File Resilience**: Guarded `STATE_FILE` and `librechat_data/security_keys.json` JSON loading in Cell 2 against malformed files, switched `stop_process` port polling to `port_listening()`, closed `MongoClient` cleanly on ping failure, and removed `.tmp` files if Google Drive backup/cache copies fail.
- **Benchmark Stream Error Handling**: Cell 3 `run_benchmark` now detects Ollama NDJSON `error` events and incomplete streams instead of reporting `0.0 tok/s` as a successful run.

## 2026-12-10 -- TryCloudflare 429 Auto-Fallback & Python 3.13 Colab Fix

### Added
- **TryCloudflare HTTP 429 Retry & Automatic `localhost.run` SSH Fallback**: When `trycloudflare.com` rate-limits a shared Google Colab IP (`status 429: [10000] Tunnelstore request failed`), Cell 2 retries once with backoff and then automatically falls back to a free zero-token `localhost.run` SSH tunnel (`--output json`, `.lhr.life` HTTPS URL).
- **Direct `localhost.run` Option & Watchdog Support**: Added `localhost.run (Free, SSH No Token)` as a first-class option in `TUNNEL_METHOD`, with full Watchdog auto-reconnect, process cleanup, and Cell 3 log viewer support (`localhost_run_*.log`).

### Fixed
- **Python 3.13 IPython `ultratb.py` Crash on Error Exit**: Removed `raise SystemExit(1)` inside `except RuntimeSetupError` handlers in Cells 1 and 2 so handled configuration/tunnel errors render their structured report cleanly without triggering IPython's Python 3.13 `AttributeError`/`TypeError` internal traceback.
- **Orphaned Service Cleanup on Tunnel Failure**: Added `cleanup_failed_launch` in Cell 2 so a failed tunnel startup cleanly shuts down any newly launched API Gateway or LibreChat/MongoDB process instead of leaving untracked processes running.
- **Gateway Proxy Headers**: Added `X-Forwarded-Proto` and `X-Forwarded-Host` to `PROXY_HEADERS` in `GATEWAY_CODE` for defense-in-depth behind SSH reverse proxies.

## 2026-12-10 -- Parameter Presets, Native Colab Output & Stability Audit

### Added
- **Inference Parameter Presets (`PARAMETER_PRESET`)**: Added built-in `Coding Agent` (`temp=0.15`, `top_p=0.85`, `top_k=30`, `min_p=0.05`, `repeat_penalty=1.05`, `repeat_last_n=64`), `Chat Bot` (`temp=0.7`, `top_p=0.9`, `top_k=40`, `min_p=0.05`, `repeat_penalty=1.12`, `repeat_last_n=256`), and `Custom (Manual)` modes in Cell 1 without introducing model presets.
- **Atomic State Persistence**: Added `write_json_atomic` in Cell 2 for `active_service_pids.json` and `active_service.json` to prevent partial reads during watchdog updates.

### Changed
- **Removed Version Labels**: Standardized branding to **Bamboysan LLM Runtime COLAB** across all cells, headers, state metadata, diagnostics exports, and user agents.
- **Replaced Blue HTML/CSS UI Panels**: Removed `display(HTML(...))` styled cards across Cells 1, 2, and 3 in favor of clean, structured plain-text terminal output (`render_report`) that matches native Google Colab Light and Dark themes.

### Fixed
- **Float String Integer Parsing (`parse_int`)**: Normalized values such as `"64.0"` before stripping thousand separators so they parse as `64` instead of `640`.
- **Untagged Model Active Selection & Preload Matching**: Matched downloaded models and `/api/ps` entries via `normalize_tag()` and wrote `STATE_FILE` prior to VRAM preload so interrupted warmups do not lose state.
- **Virtualized GPU Metric Parsing**: Handled float and `[N/A]` `nvidia-smi` fields safely in Cell 1 GPU detection and Cell 3 hardware telemetry (`_fmt_gpu_metric`).
- **Watchdog Shutdown Race & Stale Service Cleanup**: Added `stop_evt.is_set()` guards around tunnel reconnects (killing leaked child processes on late stop) and cleared stale `active_service.json` when stopping all services.
- **Cell 3 Live Tunnel Probing & Local Logs**: Probed `/health`, `/healthz`, or `/v1/models` based on the active service, guarded malformed `STATE_FILE` JSON, and included local `/content/runtime_logs/cloudflared_*.log` in log inspection.
- **API Key Rotation Notice**: Logged an explicit `[INFO]` notice when `ROTATE_API_KEY` is ignored because `CUSTOM_API_KEYS` is set.

## 2026-12-08 -- Tunnel Reliability Audit

### Fixed
- **Gateway Restart Race Condition**: `stop_all_previous_services` now waits until ports `11435` / `3080`, `ollama_gateway.py`, and `cloudflared` have fully exited before launching replacements, preventing `Address already in use` and false-positive port checks.
- **TryCloudflare URL Extraction**: Ignored reserved subdomains (`api.trycloudflare.com`, `www.trycloudflare.com`, `argotunnel.trycloudflare.com`) and waited for `Registered tunnel connection` before probing public endpoints.
- **Cloudflare Named Tunnel Error Detection**: Terminated hung `cloudflared` processes and raised `RuntimeSetupError` when no tunnel connection registers within 30 seconds instead of reporting false `ONLINE`.
- **Tunnel Watchdog Zombie Detection**: Tracked `Popen` handles via `proc.poll()` and inspected `/proc/<pid>/stat` state to reliably detect crashed child processes, guarded state updates with a lock, and preserved `local_port` in `active_service.json`.
- **Google Drive FUSE Log Lag**: Wrote live `cloudflared` logs to local NVMe (`/content/runtime_logs/`) and mirrored snapshots to Drive after startup.
- **Strict Public URL Health Checks**: Restricted valid probe responses to `(200, 204, 301, 302, 401)` so Cloudflare `403`/`404` error pages are no longer falsely marked as verified (applied in both Cell 2 and Cell 3).
- **Cloudflare Stability & Cleanup**: Switched `cloudflared` to `--protocol http2` for Colab reliability, terminated orphan processes on TryCloudflare timeout, and installed the `cloudflared` binary atomically with version verification.
- **API Gateway Headers & Metrics Security**: Stripped `Accept-Encoding` and `Origin` before forwarding to localhost Ollama (preserving token counting and avoiding CORS `403`), expanded `/metrics` proxy header checks (`CF-Connecting-IP`, `CF-Ray`, `Forwarded`, `X-Real-IP`), and added `X-Accel-Buffering: no` for SSE streams.
- **Ngrok Domain Normalization**: Sanitized `NGROK_STATIC_DOMAIN` inputs containing `https://` or trailing paths and skipped redundant retries when `host_header` was not used.

## 2026-12-08 -- Initial Release

### Added
- **Cell 3 - Telemetry, Benchmark & Diagnostics**: On-demand console displaying live service health, GPU VRAM/utilization/temperature/power, RAM/CPU/disk usage, `/api/ps` GPU vs CPU offload split, per-key API Gateway usage metrics, one-click streaming benchmark (TTFT, prefill tok/s, generation tok/s), recent log viewer, and sanitized JSON diagnostics export.
- **Cloudflare Named Tunnel Support**: Permanent custom domain hosting via `CF_TUNNEL_TOKEN` (Colab Secrets supported, passed through `TUNNEL_TOKEN` env var) and `CF_CUSTOM_DOMAIN`.
- **Auto-Reconnect Tunnel Watchdog**: Background health monitor (45s interval) that detects dropped Cloudflare tunnels, restarts them automatically, and updates `active_service.json` and `tunnel_watchdog.log`.
- **API Gateway Rate Limiting & Usage Tracking**: Configurable per-key sliding-window rate limiting (`RATE_LIMIT_RPM`, HTTP 429 with `Retry-After` and `X-RateLimit-*` headers), OpenAI SSE/JSON and Ollama NDJSON token accounting, `/metrics` endpoint, and periodic persistence to `logs/gateway_usage.json`.
- **Multi-Format Client Snippets**: cURL, OpenAI Python SDK, and IDE/Client JSON configuration blocks in the URL Tunnel report.
- **Automatic VRAM Fit Analysis & Preloading**: Architecture-based KV cache footprint calculation with actionable tuning recommendations plus optional `PRELOAD_MODEL_TO_VRAM` warmup.
- **Extended Modelfile Controls**: Added `repeat_last_n`, `MAX_OUTPUT_TOKENS` (`num_predict`), optional `SYSTEM_PROMPT`, and `Default` model-native context option without artificial server caps.
- **2-Generation LibreChat Database Backup**: Rotates `mongodb_backup.tar.zst` to `mongodb_backup.prev.tar.zst` with `fsyncLock` consistency and `tar -I zstd -tf` integrity verification on restore.
- **Structured Error Reporting**: Actionable `RuntimeSetupError` diagnostics instead of raw tracebacks.
- **Automated CI Validation**: Added `scripts/validate_notebook.py` and `.github/workflows/validate.yml`.

### Changed
- Renamed application and notebook to **Bamboysan LLM Runtime COLAB**.
- Removed hardcoded model presets and forced Hugging Face quantization overrides so downloads adapt directly to the model specified in `DOWNLOAD_MODELS`.
- Removed SillyTavern and Danbooru services; focused Cell 2 exclusively on `URL Tunnel` and `LibreChat Web UI`.
- Replaced raw ANSI CLI pull logs with clean 10%-step Ollama REST API pull progress.
