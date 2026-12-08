# Changelog

All notable changes to **Bamboysan LLM Runtime COLAB** are documented in this file.

## [2.1.0] - 2026-12-08

### Added
- **Cell 3 - Telemetry, Benchmark & Diagnostics**: On-demand console displaying live service health, GPU VRAM/utilization/temperature/power, RAM/CPU/disk usage, `/api/ps` GPU vs CPU offload split, per-key API Gateway usage metrics, one-click streaming benchmark (TTFT, prefill tok/s, generation tok/s), recent log viewer, and sanitized JSON diagnostics export.
- **Cloudflare Named Tunnel Support**: Permanent custom domain hosting via `CF_TUNNEL_TOKEN` (Colab Secrets supported, passed through `TUNNEL_TOKEN` env var) and `CF_CUSTOM_DOMAIN`.
- **Auto-Reconnect Tunnel Watchdog**: Background health monitor (45s interval) that detects dropped Cloudflare tunnels, restarts them automatically, and updates `active_service.json` and `tunnel_watchdog.log`.
- **API Gateway Rate Limiting & Usage Tracking**: Configurable per-key sliding-window rate limiting (`RATE_LIMIT_RPM`, HTTP 429 with `Retry-After` and `X-RateLimit-*` headers), OpenAI SSE/JSON and Ollama NDJSON token accounting, `/metrics` endpoint, and periodic persistence to `logs/gateway_usage.json`.
- **Multi-Format Client Snippets**: Copyable cURL, OpenAI Python SDK, and IDE/Client JSON configuration blocks in the URL Tunnel panel.
- **Automatic VRAM Fit Analysis & Preloading**: Architecture-based KV cache footprint calculation with actionable tuning recommendations plus optional `PRELOAD_MODEL_TO_VRAM` warmup.
- **Extended Modelfile Controls**: Added `repeat_last_n`, `MAX_OUTPUT_TOKENS` (`num_predict`), optional `SYSTEM_PROMPT`, and `Default` model-native context option without artificial server caps.
- **2-Generation LibreChat Database Backup**: Rotates `mongodb_backup.tar.zst` to `mongodb_backup.prev.tar.zst` with `fsyncLock` consistency and `tar -I zstd -tf` integrity verification on restore.
- **Structured Error Panels**: Actionable `RuntimeSetupError` diagnostics instead of raw tracebacks.
- **Automated CI Validation**: Added `scripts/validate_notebook.py` and `.github/workflows/validate.yml`.

### Changed
- Renamed application and notebook to **Bamboysan LLM Runtime COLAB**.
- Removed hardcoded model presets and forced Hugging Face quantization overrides so downloads adapt directly to the model specified in `DOWNLOAD_MODELS`.
- Removed SillyTavern and Danbooru services; focused Cell 2 exclusively on `URL Tunnel` and `LibreChat Web UI`.
- Replaced raw ANSI CLI pull logs with clean 10%-step Ollama REST API pull progress.
- Standardized UI output on an icon-free dark enterprise HTML panel with one-click copy buttons.
