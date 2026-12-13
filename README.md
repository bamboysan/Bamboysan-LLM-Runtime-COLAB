# Bamboysan LLM Runtime COLAB

Managed Ollama LLM runtime environment for Google Colab, engineered for production inference, authenticated OpenAI-compatible API serving, persistent LibreChat Web UI hosting, and live telemetry benchmarking.

[Open in Google Colab](https://colab.research.google.com/github/bamboysan/Bamboysan-LLM-Runtime-COLAB/blob/main/Bamboysan_LLM_Runtime_COLAB.ipynb)

---

## Architecture Overview

Bamboysan LLM Runtime COLAB separates execution into three clean, form-driven cells designed to minimize memory waste and deliver deterministic startup across sessions:

```text
Google Colab GPU Runtime
|
|-- Cell 1: Ollama Engine & Model Manager
|     |-- Google Drive Workspace & Hardware Inspection
|     |-- Anti-Disconnect Keep-Alive (Browser + Background Monitor)
|     |-- Optimized Ollama Server (Flash Attention, KV Cache, Native/Fixed Context)
|     |-- Universal Model Downloader (Ollama Registry, Hugging Face GGUF & Safetensors, Direct/Local Models)
|     |-- Modelfile Injection (Coding Agent / Chat Bot / Custom Presets, GPU Offload, Batch, Max Output, repeat_last_n, System Prompt)
|     |-- Automatic VRAM Fit Analysis & Active Model VRAM Preload
|
|-- Cell 2: Service Gateway (Runs One Exclusive Service at a Time)
|     |-- Option A: URL Tunnel
|     |     |-- Local API Gateway (Port 11435): Constant-Time API Key Auth,
|     |     |   Sliding-Window Rate Limiting (RPM), Zero-Buffer Streaming, Per-Key Usage Metrics
|     |     |-- Public Tunnel: TryCloudflare (Auto-Fallback localhost.run) / localhost.run / Cloudflare Named Tunnel / Ngrok
|     |     |-- Background Tunnel Watchdog (45s Auto-Reconnect)
|     |
|     |-- Option B: LibreChat Web UI
|     |     |-- Local MongoDB + Node.js 22 LTS + Latest Stable LibreChat Build (Cached in Drive)
|     |     |-- Automated Admin Provisioning, Bcrypt Password Sync & Closed Public Registration
|     |     |-- 2-Generation Corruption-Safe MongoDB Backup Rotation (fsyncLock + Integrity Verify)
|     |     |-- Incremental Markdown & JSON Conversation Export to Google Drive
|
|-- Cell 3: Telemetry, Benchmark & Diagnostics (Optional On-Demand Console)
      |-- Live Service Health (Ollama, Gateway, LibreChat, Tunnels, Watchdog, Backup Status)
      |-- GPU Metrics (VRAM, Utilization, Temperature, Power), RAM, CPU Load, NVMe & Drive Space
      |-- Active VRAM vs CPU Offload Split Inspector (/api/ps)
      |-- One-Click Streaming Benchmark (TTFT, Prefill tok/s, Generation tok/s)
      |-- Per-Key API Gateway Usage Summary, Log Tail Viewer & Sanitized Diagnostics JSON Export
```

---

## Key Features

- **Flexible Model Ingestion (Single GGUF, Sharded Multi-File GGUF & Safetensors)**: Download from Ollama registry tags (`model:tag`, `user/model:tag`), `ollama pull`/`ollama run` commands, `ollama.com` URLs, Hugging Face single-file GGUF, multi-file sharded GGUF (`00001-of-0000N` -- automatically downloads all shards, merges via prebuilt `llama-gguf-split --merge`, and deletes temporary shards), or Safetensors repositories (`hf.co/user/repo`, `hf.co/user/repo:UD-Q4_K_M`, `/tree/main/<quant>` subfolder URLs), direct `.gguf`/`.safetensors` URLs (`/blob/` or `/resolve/`), external `.gguf` links, or local/Drive `.gguf` files and Safetensors folders. Automatically filters out auxiliary LoRA/mmproj GGUF files from base model selection. Enable `INSPECT_HF_QUANTIZATIONS` to list all available quantizations in a Hugging Face repo with shard counts, sizes (GB), GPU VRAM fit estimates, and copy-ready `hf.co/...:<quant>` tags before downloading. Quantization automatically matches the model you provide (Safetensors repos import native weights unless you append a quantization suffix such as `:Q4_K_M` or `:Q8_0`).
- **Native Model Context Support (`Default`)**: Uses each model's true native context length extracted from GGUF metadata (prioritizing primary text architecture on multimodal models) without artificial server-side caps. Fixed context caps remain available and are automatically clamped to each model's native maximum.
- **Inference Parameter Presets & Full Control**: Choose built-in sampling presets for **`Coding Agent`** (`temperature=0.15`, `top_p=0.85`, `top_k=30`, `min_p=0.05`, `repeat_penalty=1.05`, `repeat_last_n=64`), **`Chat Bot`** (`temperature=0.7`, `top_p=0.9`, `top_k=40`, `min_p=0.05`, `repeat_penalty=1.12`, `repeat_last_n=256`), or **`Custom (Manual)`**, combined with `num_gpu`, `num_batch`, `num_predict` (`MAX_OUTPUT_TOKENS`), and optional `SYSTEM_PROMPT`, applied cleanly to Modelfiles without duplicating weights on disk.
- **VRAM Fit Analysis & Preloading**: Computes architecture-accurate KV cache memory requirements against your Colab GPU (T4, L4, A100, H100), flags offload risk with concrete tuning recommendations, and preloads the active model into VRAM to eliminate cold-start latency.
- **Commercial-Grade API Gateway**: Protects Ollama behind constant-time `hmac.compare_digest` API key verification (`Authorization: Bearer` or `X-API-Key`), sliding-window per-key rate limiting (`HTTP 429` with `Retry-After` and `X-RateLimit-*` headers), zero-buffer SSE/NDJSON streaming, rotating access logs, and per-key token/latency metrics.
- **Resilient Public Tunnels & Permanent Custom Domains**: Supports free ephemeral TryCloudflare URLs (with automatic HTTP 429 retry and seamless `localhost.run` SSH fallback when shared Colab IPs are rate-limited), direct `localhost.run` SSH tunnels, permanent custom domains via Cloudflare Zero Trust Named Tunnels (`CF_TUNNEL_TOKEN` passed via environment variable, never CLI args), and Ngrok (including static domains), protected by an automated 45-second reconnect watchdog.
- **Production LibreChat Hosting**: Automatically builds and caches the latest stable LibreChat release in Drive, manages admin credentials safely, closes public registration once initialized, rotates 2-generation MongoDB backups with archive integrity checks, and exports conversations incrementally to Markdown and JSON.
- **Clean Native Colab Output**: Icon-free, structured plain-text reports that adapt automatically to Colab Light and Dark themes (no custom blue HTML/CSS panels), displaying clickable HTTPS endpoints, API keys, credentials, cURL commands, OpenAI Python SDK snippets, and IDE JSON configs.

---

## Quick Start

1. **Open the Notebook in Google Colab**
   Use the link at the top of this page or upload `Bamboysan_LLM_Runtime_COLAB.ipynb` to Google Colab.
2. **Select a GPU Runtime**
   Go to `Runtime -> Change runtime type` and select a GPU accelerator (`T4`, `L4`, `A100`, etc.).
3. **Configure Colab Secrets (Recommended)**
   Open the **Secrets** panel (key icon in the left Colab sidebar) and add any secrets you plan to use:

| Secret Name | Required For | Notes |
| :--- | :--- | :--- |
| `HF_TOKEN` | Gated or private Hugging Face repositories | Read automatically when `HF_TOKEN_INPUT` is blank |
| `CF_TUNNEL_TOKEN` | Cloudflare Named Tunnel (custom domain) | Passed securely via `TUNNEL_TOKEN` environment variable |
| `NGROK_AUTH_TOKEN` | Ngrok tunnels | Read automatically when `NGROK_AUTH_TOKEN` is blank |

4. **Run Cell 1 (Ollama Engine & Model Manager)**
   Select a parameter preset (`Coding Agent`, `Chat Bot`, or `Custom (Manual)`), enter one or more model identifiers in `DOWNLOAD_MODELS` (comma-separated), and run Cell 1.
5. **Run Cell 2 (Service Gateway)**
   Choose either `URL Tunnel` or `LibreChat Web UI`, select your tunnel provider, and run Cell 2. Copy the generated endpoint, API key, or credentials directly from the structured plain-text summary.
6. **Run Cell 3 (Optional Telemetry & Benchmark)**
   Run Cell 3 anytime to measure real-world `TTFT`, `prompt tok/s`, and `eval tok/s`, inspect GPU vs CPU layer split, view API key usage statistics, or export a diagnostics report.

---

## Google Drive Workspace Layout

By default, persistent files are stored under `/content/drive/MyDrive/AI_LLM_Workspace`:

```text
AI_LLM_Workspace/
|-- chat_history/librechat_json/   # Incremental JSON conversation exports
|-- librechat_data/                # Admin credentials, security keys, uploads, 2-gen MongoDB backups
|-- logs/                          # Server logs, gateway access/usage metrics, active_service.json, diagnostics
|-- models/                        # Used only when STORE_MODELS_IN_DRIVE is enabled
|-- outputs/librechat_markdown/    # Incremental Markdown conversation exports
|-- security/                      # Persisted API Gateway keys (gateway_api_keys.json)
|-- service_cache/                 # Compressed LibreChat build cache (librechat_build_cache.tar.zst)
```

---

## Documentation

- [Cloudflare Named Tunnel Setup Guide](docs/CLOUDFLARE_TUNNEL.md) -- Expose your Colab API or LibreChat permanently on your own domain.
- [API Gateway Usage & Integration](docs/API_USAGE.md) -- Authentication headers, rate limits, metrics endpoint, SDK examples, and IDE configuration.
- [LibreChat Operations Guide](docs/LIBRECHAT_GUIDE.md) -- Admin management, 2-generation backup recovery, upgrades, and Markdown/JSON exports.
- [Security Policy](SECURITY.md) -- Credential handling, secret hygiene, and key rotation.
- [Changelog](CHANGELOG.md) -- Update history and notable changes.

---

## Verification & CI

Every commit is validated automatically via GitHub Actions (`.github/workflows/validate.yml`) using `scripts/validate_notebook.py`, which verifies:

- Notebook JSON schema integrity and Colab `#@param` form syntax across all cells
- Python AST compilation for Cell 1, Cell 2, Cell 3, and the embedded `GATEWAY_CODE` server
- Strict icon-free pure ASCII compliance
- Unit tests covering parameter presets (`Coding Agent`, `Chat Bot`, `Custom`), context resolution, VRAM fit analysis, `SYSTEM` Modelfile rewriting, multi-source model parsing, atomic state persistence, sliding-window rate limiting, SSE/NDJSON token extraction, API key masking, and telemetry helpers

Run locally:

```bash
python scripts/validate_notebook.py
```

---

## License

This project is licensed under the [MIT License](LICENSE).
