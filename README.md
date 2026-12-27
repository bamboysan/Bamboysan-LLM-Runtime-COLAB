# Bamboysan LLM Runtime COLAB

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/bamboysan/Bamboysan-LLM-Runtime-COLAB/blob/main/Bamboysan_LLM_Runtime_COLAB.ipynb)
[![Validate Notebook](https://github.com/bamboysan/Bamboysan-LLM-Runtime-COLAB/actions/workflows/validate.yml/badge.svg)](https://github.com/bamboysan/Bamboysan-LLM-Runtime-COLAB/actions/workflows/validate.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Runtime: Colab GPU](https://img.shields.io/badge/Runtime-Google%20Colab%20GPU-F9AB00.svg)](https://colab.research.google.com/)
[![Engine: Ollama](https://img.shields.io/badge/Engine-Ollama-111111.svg)](https://ollama.com/)
[![API: OpenAI Compatible](https://img.shields.io/badge/API-OpenAI%20Compatible-10A37F.svg)](docs/API_USAGE.md)
[![Last Commit](https://img.shields.io/github/last-commit/bamboysan/Bamboysan-LLM-Runtime-COLAB)](https://github.com/bamboysan/Bamboysan-LLM-Runtime-COLAB/commits/main)

Production-grade managed Ollama LLM runtime for Google Colab. Designed for high-throughput GPU inference, authenticated OpenAI-compatible API serving, persistent LibreChat Web UI hosting, multi-format Hugging Face ingestion (single GGUF, sharded multi-file GGUF, and Safetensors), and live telemetry benchmarking.

---

## Contents

- [Architecture Overview](#architecture-overview)
- [Supported Model Formats & Input Examples](#supported-model-formats--input-examples)
- [Inference Parameter Presets](#inference-parameter-presets)
- [Public Tunnel Providers](#public-tunnel-providers)
- [Quick Start](#quick-start)
- [Google Drive Workspace Layout](#google-drive-workspace-layout)
- [Documentation](#documentation)
- [Verification & CI](#verification--ci)
- [License](#license)

---

## Architecture Overview

Execution is separated into three form-driven cells to eliminate RAM/VRAM waste and guarantee clean restarts across Colab sessions:

```text
Google Colab GPU Runtime
|
|-- Cell 1: Ollama Engine & Model Manager
|     |-- Google Drive Workspace, GPU Detection & Anti-Disconnect Keep-Alive
|     |-- Optimized Ollama Server (Flash Attention, q8_0 KV Cache, Native/Fixed Context, Physical-Core num_thread)
|     |-- Universal Model Downloader (Ollama, Single GGUF, Sharded GGUF + Auto-Merge, Safetensors, max_workers=16)
|     |-- Zero-Copy Local NVMe GGUF Registration (/api/create + HF lfs.sha256) & 3-Layer Skip-If-Installed Re-Runs
|     |-- On-Demand HF Quantization Inspector & Optional mmproj Vision / LoRA Adapter Attachment
|     |-- Fast In-Place Modelfile Tuning (Coding Agent / Chat Bot / Custom Presets, GPU Offload, System Prompt)
|     |-- Architecture-Aware VRAM Analysis & Active Model VRAM Preloading
|
|-- Cell 2: Service Gateway (Runs One Exclusive Service at a Time)
|     |-- Option A: URL Tunnel
|     |     |-- Local API Gateway (Port 11435): Constant-Time API Key Auth,
|     |     |   Sliding-Window Rate Limiting (RPM), Zero-Buffer SSE Streaming, Per-Key Metrics
|     |     |-- Resilient Tunnels: TryCloudflare (Auto-Fallback localhost.run),
|     |     |   localhost.run SSH, Cloudflare Named Tunnel, or Ngrok
|     |     |-- Background Tunnel Watchdog (45s Auto-Reconnect)
|     |
|     |-- Option B: LibreChat Web UI
|     |     |-- Local MongoDB + Node.js 22 LTS + Latest Stable LibreChat (Cached in Drive)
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

## Key Capabilities

- **Zero-Friction Universal Model Ingestion**: Handles Ollama registry tags, single-file GGUF, **sharded multi-file GGUF** (`00001-of-0000N` -- automatically downloads all shards with `max_workers=16`, merges via prebuilt `llama-gguf-split --merge`, and deletes raw shards immediately), **Hugging Face Safetensors** (`config.json` + `*.safetensors` + tokenizer), external `.gguf` links, and local/Drive models. Supports modern MoE and sparse N-gram architectures via always-latest Ollama releases.
- **Zero-Copy GGUF Registration & Skip-If-Installed Re-Runs**: On local NVMe storage, GGUF models are registered directly into Ollama via atomic move (`os.replace`) or hardlink (`os.link`) + `HEAD /api/blobs` verification + `POST /api/create` (reusing Hugging Face `lfs.sha256` metadata to skip local re-hashing on single GGUF files and cutting peak registration disk space from 2x to 1x, with automatic rollback and CLI fallback). Re-running Cell 1 automatically skips already-installed models via 3-layer detection (`MODEL_ALIAS`, persisted `source_tag_map`, and pre-download tag prediction) and skips redundant Ollama restarts when server env settings are unchanged.
- **Instant In-Place Parameter Tuning**: Changing `DEFAULT_CONTEXT_LENGTH`, `PARAMETER_PRESET`, or `SYSTEM_PROMPT` updates installed models in about 1 second via `FROM <model_tag>` without re-hashing model weight blobs (and skips `ollama create` completely in 0 seconds when parameters already match).
- **On-Demand Hugging Face Quantization Inspector**: Enable `INSPECT_HF_QUANTIZATIONS` in Cell 1 to inspect any Hugging Face repository without downloading -- displays all available quantizations sorted by size, shard counts, GPU VRAM fit estimates, and copy-ready `hf.co/owner/repo:<quant>` tags.
- **Optional Vision (`mmproj`) & LoRA Adapter Control**: Auxiliary `mmproj` and LoRA GGUF files are filtered out of base-model selection by default to prevent accidental mismatches. Enable `INCLUDE_MMPROJ_VISION` or `INCLUDE_LORA_ADAPTER` whenever you want them downloaded and attached via Modelfile (`FROM <mmproj>` / `ADAPTER <lora>`), with staged automatic fallback to base-only import if Ollama rejects an auxiliary file.
- **Native Model Context (`Default`)**: Uses each model's true native context length extracted from GGUF metadata (prioritizing primary text architecture on multimodal models) without artificial server-side caps, while still supporting custom fixed context caps.
- **Commercial-Grade API Gateway**: Secures Ollama behind constant-time `hmac.compare_digest` API key verification (`Authorization: Bearer` or `X-API-Key`), per-key sliding-window rate limiting (`HTTP 429` with `Retry-After` and `X-RateLimit-*` headers), zero-buffer SSE/NDJSON streaming, local NVMe live logs, non-blocking metrics flushing, and persisted usage metrics.
- **Clean Native Colab Output**: Icon-free, structured plain-text terminal reports that adapt automatically to Google Colab Light and Dark themes (no custom blue HTML/CSS panels), displaying clickable HTTPS URLs, API keys, credentials, cURL commands, OpenAI Python SDK snippets, and IDE JSON configs.

---

## Supported Model Formats & Input Examples

Enter one or more comma-separated entries into `DOWNLOAD_MODELS` in Cell 1:

| Source Format | Example Input | Behavior |
| :--- | :--- | :--- |
| Ollama Registry | `model:tag` or `ollama pull model:tag` | Pulls directly via Ollama REST API with 10%-step progress |
| HF Single-File GGUF | `hf.co/owner/model-GGUF:Q4_K_M` | Uses native Ollama OCI pull (or HF Hub + zero-copy `/api/create` using Hub `lfs.sha256`) |
| HF Sharded Multi-File GGUF | `https://huggingface.co/owner/repo/tree/main/UD-Q4_K_M` | Auto-downloads all `00001-of-0000N` shards (`max_workers=16`), merges with `llama-gguf-split --merge`, removes raw shards, and registers zero-copy in Ollama |
| HF Safetensors (Native) | `https://huggingface.co/owner/model-safetensors` | Auto-detects `config.json` + `*.safetensors` + tokenizer, downloads (`max_workers=16`), and imports native weights via `ollama create` |
| HF Safetensors (Quantized) | `hf.co/owner/model-safetensors:Q4_K_M` | Downloads Safetensors and quantizes on import via `ollama create --quantize q4_K_M` |
| Direct File URL | `https://huggingface.co/owner/repo/blob/main/model.gguf` | Downloads file (or full shard set if sharded) and registers zero-copy |
| Local / Drive Path | `/content/drive/MyDrive/models/model.gguf` or Safetensors folder | Registers directly (hardlink zero-copy on local NVMe) without deleting your source files |

---

## Inference Parameter Presets

Select `PARAMETER_PRESET` in Cell 1 Section 3 (`GPU_OFFLOAD_LAYERS`, `BATCH_SIZE`, `MAX_OUTPUT_TOKENS`, and `SYSTEM_PROMPT` apply across all presets):

| Preset | `temperature` | `top_p` | `top_k` | `min_p` | `repeat_penalty` | `repeat_last_n` | Best For |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `Coding Agent` (default) | `0.15` | `0.85` | `30` | `0.05` | `1.05` | `64` | Code generation, diffs, JSON, tool calling, deterministic agents |
| `Chat Bot` | `0.70` | `0.90` | `40` | `0.05` | `1.12` | `256` | Natural conversation, writing, reduced repetition |
| `Custom (Manual)` | Manual | Manual | Manual | Manual | Manual | Manual | Full manual control via Cell 1 sliders and inputs |

---

## Public Tunnel Providers

Select `TUNNEL_METHOD` in Cell 2 Section 2:

| Provider | Token Required | URL Persistence | Auto-Reconnect Watchdog | Notes |
| :--- | :---: | :---: | :---: | :--- |
| `TryCloudflare` (default) | No | Ephemeral | Yes (45s) | Automatically retries HTTP 429 and falls back to `localhost.run` on shared Colab IP rate limits |
| `localhost.run` | No | Ephemeral | Yes (45s) | Zero-install OpenSSH reverse tunnel (`.lhr.life` HTTPS URL) |
| `Cloudflare Named Tunnel` | `CF_TUNNEL_TOKEN` | Permanent custom domain | Yes (45s) | Free via Cloudflare Zero Trust; immune to TryCloudflare 429 limits |
| `Ngrok` | `NGROK_AUTH_TOKEN` | Ephemeral or static domain | Managed by Ngrok | Optional `NGROK_STATIC_DOMAIN` for fixed URLs |

---

## Quick Start

1. **Open the Notebook in Google Colab**
   Click the **Open in Colab** badge at the top of this page or upload `Bamboysan_LLM_Runtime_COLAB.ipynb` to Google Colab.
2. **Select a GPU Runtime**
   Go to `Runtime -> Change runtime type` and select a GPU accelerator (`T4`, `L4`, `A100`, etc.).
3. **Configure Colab Secrets (Recommended)**
   Open the **Secrets** sidebar in Google Colab and store any credentials you plan to use so they are never saved inside the notebook file:

| Secret Name | Required For | Notes |
| :--- | :--- | :--- |
| `HF_TOKEN` | Gated or private Hugging Face repositories | Read automatically when `HF_TOKEN_INPUT` is blank |
| `CF_TUNNEL_TOKEN` | Cloudflare Named Tunnel (custom domain) | Passed securely via `TUNNEL_TOKEN` environment variable |
| `NGROK_AUTH_TOKEN` | Ngrok tunnels | Read automatically when `NGROK_AUTH_TOKEN` is blank |

4. **Run Cell 1 (Ollama Engine & Model Manager)**
   Choose a parameter preset (`Coding Agent`, `Chat Bot`, or `Custom (Manual)`), enter one or more model identifiers in `DOWNLOAD_MODELS` (optionally enable `INSPECT_HF_QUANTIZATIONS` first to check available quantizations and VRAM fit), and run Cell 1. Re-running Cell 1 later to change `DEFAULT_CONTEXT_LENGTH` or `PARAMETER_PRESET` automatically skips already-installed models and applies updated parameters in place (use `REMOVE_OLLAMA_MODELS` if you want to force a fresh re-download).
5. **Run Cell 2 (Service Gateway)**
   Choose `URL Tunnel` or `LibreChat Web UI`, select your tunnel provider, and run Cell 2. Copy the generated endpoint, API key, or credentials from the structured plain-text summary.
6. **Run Cell 3 (Optional Telemetry & Benchmark)**
   Run Cell 3 anytime to measure real-world `TTFT`, `prompt tok/s`, and `eval tok/s`, inspect GPU vs CPU layer split (`/api/ps`), view per-key API usage statistics, inspect recent logs, or export a sanitized diagnostics JSON report.

---

## Google Drive Workspace Layout

By default, persistent files are stored under `/content/drive/MyDrive/AI_LLM_Workspace`:

```text
AI_LLM_Workspace/
|-- chat_history/librechat_json/   # Incremental JSON conversation exports
|-- librechat_data/                # Admin credentials, security keys, uploads, 2-gen MongoDB backups
|-- logs/                          # Persisted metadata (installed_models.json, gateway_usage.json, active_service.json, backup status, diagnostics)
|-- models/                        # Used only when STORE_MODELS_IN_DRIVE is enabled
|-- outputs/librechat_markdown/    # Incremental Markdown conversation exports
|-- security/                      # Persisted API Gateway keys (gateway_api_keys.json)
|-- service_cache/                 # Compressed LibreChat build cache (librechat_build_cache.tar.zst)
```

Live runtime logs (`ollama_server.log`, `gateway_access.log`, `gateway_server.log`, `librechat_server.log`, `mongodb.log`, `cloudflared_*.log`, `localhost_run_*.log`, `runtime_heartbeat.log`) are written to Colab's local NVMe (`/content/runtime_logs/`) to avoid Google Drive FUSE I/O latency and are inspected automatically by Cell 3.

---

## Documentation

- [Cloudflare Named Tunnel Setup Guide](docs/CLOUDFLARE_TUNNEL.md) -- Expose your Colab API or LibreChat permanently on your own domain.
- [API Gateway Usage & Integration](docs/API_USAGE.md) -- Authentication headers, rate limits, `/metrics` endpoint, SDK examples, and IDE configuration.
- [LibreChat Operations Guide](docs/LIBRECHAT_GUIDE.md) -- Admin management, 2-generation backup recovery, upgrades, and Markdown/JSON exports.
- [Security Policy](SECURITY.md) -- Credential handling, secret hygiene, and key rotation.
- [Contributing Guide](CONTRIBUTING.md) -- Development workflow and validation standards.
- [Changelog](CHANGELOG.md) -- Full history of features and fixes.

---

## Verification & CI

Every push and pull request is validated automatically via GitHub Actions (`.github/workflows/validate.yml`) across Python `3.11` and `3.13` using `scripts/validate_notebook.py`, which verifies:

- Notebook JSON schema integrity, clean metadata/outputs, clean model-agnostic defaults, and Colab `#@param` form syntax across all cells
- Python AST compilation for Cell 1, Cell 2, Cell 3, and the embedded `GATEWAY_CODE` server
- Strict icon-free pure ASCII compliance, accidental GFM double-tilde strikethrough guard, and zero hardcoded secrets or stray model remnants
- Unit tests covering parameter presets (`Coding Agent`, `Chat Bot`, `Custom`), context resolution, physical-core `num_thread`, Flash Attention auto-guard, VRAM fit analysis, `SYSTEM` Modelfile rewriting, single/sharded GGUF & Safetensors parsing, auxiliary `mmproj`/`LoRA` selection, quantization listing, skip-if-installed (`source_tag_map` & tag matching), `parameters_already_match`, zero-copy GGUF registration & rollback, atomic state persistence, `TryCloudflare`/`localhost.run` URL parsers, sliding-window rate limiting, SSE/NDJSON token extraction, API key masking, and telemetry helpers

Run locally:

```bash
python scripts/validate_notebook.py
```

---

## License

This project is licensed under the [MIT License](LICENSE).
