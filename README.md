# Bamboysan LLM Runtime COLAB

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/bamboysan/Bamboysan-LLM-Runtime-COLAB/blob/main/Bamboysan_LLM_Runtime_COLAB.ipynb)
[![Validate Notebook CI](https://github.com/bamboysan/Bamboysan-LLM-Runtime-COLAB/actions/workflows/validate.yml/badge.svg)](https://github.com/bamboysan/Bamboysan-LLM-Runtime-COLAB/actions/workflows/validate.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB.svg)](https://www.python.org/)
[![Engine: Ollama](https://img.shields.io/badge/Engine-Ollama-111111.svg)](https://ollama.com/)

Production-grade managed Ollama LLM runtime for Google Colab. Engineered for high-throughput GPU inference, authenticated OpenAI-compatible API serving, Open WebUI and LibreChat hosting, simultaneous **Dual Mode** (API Tunnel + Web UI), multi-format Hugging Face ingestion (zero-copy single GGUF, auto-merged sharded GGUF, Safetensors), hybrid-attention VRAM sizing, and warm-up-stabilized Dual-TTFT benchmarking.

---

## Contents

- [Architecture](#architecture)
- [Feature Comparison](#feature-comparison)
- [Supported Model Formats & Input Examples](#supported-model-formats--input-examples)
- [Inference Parameter Modes, Thinking Control & Context Sizing](#inference-parameter-modes-thinking-control--context-sizing)
- [Service Modes & Public Tunnel Providers](#service-modes--public-tunnel-providers)
- [Quick Start](#quick-start)
- [Ecosystem Integration](#ecosystem-integration)
- [Google Drive Workspace Layout](#google-drive-workspace-layout)
- [Contributor Workflow & CI](#contributor-workflow--ci)
- [Documentation](#documentation)
- [License](#license)

---

## Architecture

All client and Web UI inference flows through the unified local **API Gateway (`127.0.0.1:11435`)** before reaching Ollama (`127.0.0.1:11434`), ensuring consistent authentication, rate limiting, `THINKING_MODE` enforcement (with 3-stage HTTP 400 fallback), and categorized usage metrics everywhere:

```mermaid
flowchart LR
    ide["IDE / Coding Agent / SDK"] --> api_tun["Cloudflare / localhost.run / Ngrok Tunnel (API)"]
    browser["Web Browser"] --> ui_tun["Cloudflare / localhost.run / Ngrok Tunnel (Web UI)"]

    api_tun --> gw["API Gateway :11435 (Auth + RateLimit + Thinking + Metrics)"]
    ui_tun --> ow["Open WebUI :8080 (Fast Chat + Thinking UI)"]
    ui_tun --> lc["LibreChat :3080 (Enterprise + MongoDB)"]

    ow --> gw
    lc --> gw
    gw --> ollama["Ollama Engine :11434 (FlashAttn + q8_0 KV + Auto-VRAM)"]
    ollama --> gpu["NVIDIA GPU (T4 / L4 / A100 / H100)"]
```

Execution in Colab is organized into three form-driven cells (plus Cell 0 overview):

- **Cell 1 -- Ollama Engine & Model Manager**: Drive workspace, GPU inspection, anti-disconnect keep-alive, optimized Ollama server (`Flash Attention`, `q8_0` KV cache, physical-core `num_thread`), universal model downloader (Ollama, zero-copy HF GGUF, sharded GGUF auto-merge with `max_workers=16`, Safetensors), `INSPECT_HF_QUANTIZATIONS`, optional `mmproj`/LoRA, `Model Default (Native)` vs `Custom (Manual)` tuning, and hybrid-attention `Auto (Fit VRAM)` context sizing.
- **Cell 2 -- Service Gateway**: Launches the unified local API Gateway (`:11435`) plus your chosen service mode (`URL Tunnel`, `Open WebUI`, `LibreChat`, or simultaneous `Dual Mode`), independent auto-reconnecting Tunnel Watchdog (45s), optional `MASK_API_KEY_IN_OUTPUT`, and 2-generation Drive backups.
- **Cell 3 -- Telemetry, Benchmark & Diagnostics**: Live health checks (Ollama, Gateway, Open WebUI, LibreChat, tunnels, watchdog, backups), GPU telemetry, `/api/ps` VRAM vs CPU split, warm-up-stabilized Dual-TTFT benchmark (`First Token / Thinking` vs `First Answer`), categorized error breakdowns (`4xx`/`5xx`/`disc/499`/`429`), log viewer, and sanitized JSON diagnostics export.

---

## Feature Comparison

| Capability | Typical Basic Colab Ollama Script | Bamboysan LLM Runtime COLAB |
| :--- | :--- | :--- |
| Hugging Face GGUF & Sharded Import | Manual `wget` + 2x disk copy + slow re-hash | Zero-copy NVMe blob registration (`lfs.sha256` reuse), `max_workers=16` sharded auto-merge, Safetensors import, 3-layer skip-if-installed |
| Context & VRAM Management | Hardcoded 2K-8K or OOM crash on 131K+ native models | Hybrid-attention-aware `Auto (Fit VRAM)` (`head_count_kv` arrays, `full_attention_interval`, `sliding_window`) + VRAM-proportional CPU-offload cap |
| Sampling & Reasoning Control | Global preset overrides that break reasoning models | `Model Default (Native)` first + clean override stripping + Gateway `THINKING_MODE` pass-through with 3-stage HTTP 400 fallback |
| API Security & Dual Serving | Unauthenticated raw port `11434`, one tunnel only | Constant-time API key auth, sliding-window RPM rate limiter, rate-limit-exempt `"webui-internal"` Web UI channel, `MASK_API_KEY_IN_OUTPUT`, and simultaneous **Dual Mode** |
| Web UIs & Persistence | Ephemeral UI lost on Colab disconnect | **Open WebUI** (isolated `/content/openwebui_venv`, `ENABLE_PERSISTENT_CONFIG=false`, online SQLite backup) + **LibreChat** (2-gen MongoDB rotation + Drive build cache + MD/JSON export) |
| Telemetry & Benchmarking | None or cold-start skewed `temperature=0.0` runs | Non-timed warm-up, native sampling, **Dual-TTFT** (`Thinking` vs `Answer`), categorized `4xx`/`5xx`/`499` metrics |
| Maintainability & Quality | Monolithic hand-edited `.ipynb` with no tests | Modular `src/colab_runtime/` + deterministic `scripts/build_notebook.py` bundler + GitHub Actions CI across Python 3.11 & 3.13 |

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

## Inference Parameter Modes, Thinking Control & Context Sizing

Configure these options in Cell 1 Sections 2, 3 & 4 (`GPU_OFFLOAD_LAYERS`, `BATCH_SIZE`, `MAX_OUTPUT_TOKENS`, and `SYSTEM_PROMPT` apply in all modes):

### Parameter Mode (`PARAMETER_MODE`)

| Mode | Injected Modelfile Parameters | Best For |
| :--- | :--- | :--- |
| `Model Default (Native)` (default) | Runtime only (`num_ctx`, `num_gpu`, `num_batch`, `num_thread`, `num_predict`) + optional `SYSTEM_PROMPT`. Sampling keys are NOT injected; switching back from `Custom (Manual)` or legacy presets cleanly strips stale overrides (and clearing `SYSTEM_PROMPT` strips stale `SYSTEM` blocks) while preserving `TEMPLATE` and `ADAPTER`. | Reasoning/thinking models, coding agents, and multi-model workspaces where each model or IDE controls its own optimal sampling |
| `Custom (Manual)` | Runtime keys + manual `temperature`, `top_p`, `top_k`, `min_p`, `repeat_penalty`, `repeat_last_n`, `presence_penalty`, `frequency_penalty` | Enforcing fixed server-side sampling parameters across all clients |

### Thinking Mode (`THINKING_MODE`)

| Mode | Unified API Gateway Behavior (`:11435` -- API, Open WebUI & LibreChat) |
| :--- | :--- |
| `Auto (Model Default)` (default) | Forwards request bodies completely untouched |
| `Thinking ON (Full Reasoning)` | Injects default `think: true` on `/api/chat` and `/api/generate`, and uses a 3-stage fallback on `/v1/chat/completions` (`think + chat_template_kwargs.enable_thinking` -> `think`-only -> unmodified body on HTTP `400`) |
| `Thinking OFF (Fast Direct)` | Injects default `think: false` / `enable_thinking: false` using the same client-override precedence and 3-stage HTTP `400` fallback |

Explicit client values (`think`, `reasoning_effort`, or `chat_template_kwargs.enable_thinking`) always take priority and are never overwritten.

### Context Length (`DEFAULT_CONTEXT_LENGTH`)

- `Auto (Fit VRAM)` (default): Uses hybrid-attention-aware KV cache estimation (`head_count_kv` per-layer arrays, `full_attention_interval`, `sliding_window`) with `KV_CACHE_TYPE = "q8_0"` to select the largest candidate tier (`4096` to `262144`, clamped to native context) fitting within 90% of GPU VRAM (minimum `8192` when native context allows). When model weights exceed GPU VRAM (hybrid CPU offload), enforces a VRAM-proportional KV cap (`min(2.5 GiB, 15% GPU VRAM)`) so smaller GPUs (such as 15 GB T4) select `16384` safely while L4/A100/H100 select `32768`.
- `Default`: Uses each model's full uncapped native context length.
- Fixed integer (`4096` .. `262144` or custom): Caps `num_ctx` at the specified value (clamped to native context).

> **Streaming over Cloudflare / TryCloudflare**: Cloudflare tunnels enforce an idle read timeout (about 100 seconds) on non-streaming HTTP requests. Always enable `stream: true` in coding agents, IDEs, and OpenAI SDK clients to prevent `524`/`499` disconnects during long reasoning chains.

---

## Service Modes & Public Tunnel Providers

### Service Modes (`SELECT_SERVICE` in Cell 2)

| Mode | Exposed Services | Backend Routing |
| :--- | :--- | :--- |
| `URL Tunnel (API Only)` (default) | Authenticated OpenAI + Ollama API (`:11435`) | `:11435 -> Ollama :11434` |
| `Open WebUI (Fast Chat + Thinking UI)` | Open WebUI (`:8080`, isolated venv, `ENABLE_PERSISTENT_CONFIG=false`) with native `<think>` UI & SQLite backups | `:8080 -> :11435 (webui-internal) -> :11434` |
| `LibreChat Web UI (Enterprise + MongoDB)` | LibreChat (`:3080`) + MongoDB 2-gen backups + MD/JSON export | `:3080 -> :11435 (webui-internal) -> :11434` |
| `Dual Mode (API Tunnel + Open WebUI)` | Simultaneous API Tunnel (`:11435`) + Open WebUI (`:8080`, rate-limit-exempt internal key) | External keys & `webui-internal` via `:11435 -> :11434` |
| `Dual Mode (API Tunnel + LibreChat)` | Simultaneous API Tunnel (`:11435`) + LibreChat (`:3080`, rate-limit-exempt internal key) | External keys & `webui-internal` via `:11435 -> :11434` |

### Public Tunnel Providers (`TUNNEL_METHOD` in Cell 2)

| Provider | Token Required | URL Persistence | Dual Mode Behavior |
| :--- | :---: | :---: | :--- |
| `TryCloudflare` (default) | No | Ephemeral | Opens two independent TryCloudflare tunnels (auto-fallback `localhost.run` on HTTP 429) |
| `localhost.run` | No | Ephemeral | Opens two independent zero-install OpenSSH reverse tunnels (`.lhr.life`) |
| `Cloudflare Named Tunnel` | `CF_TUNNEL_TOKEN` | Permanent custom domain | Binds custom domain to Web UI + free TryCloudflare (`localhost.run` fallback) companion for API |
| `Ngrok` | `NGROK_AUTH_TOKEN` | Ephemeral or static domain | Binds Ngrok to Web UI + free TryCloudflare (`localhost.run` fallback) companion for API |

---

## Quick Start

1. **Open the Notebook in Google Colab**
   Click the **Open in Colab** badge at the top of this page. `Bamboysan_LLM_Runtime_COLAB.ipynb` is 100% self-contained -- no repository cloning required.
2. **Select a GPU Runtime**
   Go to `Runtime -> Change runtime type` and choose a GPU accelerator (`T4`, `L4`, `A100`, or `H100`).
3. **Configure Colab Secrets (Recommended)**
   Store credentials in Colab's **Secrets** sidebar so they never live in the notebook:

| Secret Name | Required For | Notes |
| :--- | :--- | :--- |
| `HF_TOKEN` | Gated or private Hugging Face repositories | Read automatically when `HF_TOKEN_INPUT` is blank |
| `CF_TUNNEL_TOKEN` | Cloudflare Named Tunnel (custom domain) | Passed securely via `TUNNEL_TOKEN` environment variable |
| `NGROK_AUTH_TOKEN` | Ngrok tunnels | Read automatically when `NGROK_AUTH_TOKEN` is blank |

4. **Run Cell 1 (Ollama Engine & Model Manager)**
   Keep `PARAMETER_MODE = "Model Default (Native)"`, `DEFAULT_CONTEXT_LENGTH = "Auto (Fit VRAM)"`, and choose your desired `THINKING_MODE`. Enter model sources in `DOWNLOAD_MODELS` and run Cell 1.
5. **Run Cell 2 (Service Gateway)**
   Pick `URL Tunnel (API Only)`, `Open WebUI`, `LibreChat Web UI`, or `Dual Mode`, optionally enable `MASK_API_KEY_IN_OUTPUT` for demos/screenshots, and run Cell 2.
6. **Run Cell 3 (Optional Telemetry & Benchmark)**
   Run Cell 3 anytime for warm-up-stabilized Dual-TTFT benchmarks, GPU vs CPU split inspection (`/api/ps`), categorized gateway error metrics, live logs, or diagnostics JSON export.

---

## Ecosystem Integration

Part of the **Bamboysan Local LLM** open-source ecosystem alongside **[UltronForge](https://github.com/bamboysan/ultronforge)**:

> **Quantize & Full-Mode Benchmark with [UltronForge](https://github.com/bamboysan/ultronforge) -> Deploy in 1 Click with Bamboysan-LLM-Runtime-COLAB**

Use **UltronForge** to craft custom GGUF quantizations, calibrate importance matrices, and benchmark full-mode reasoning quality, then paste your Hugging Face repository or direct GGUF link straight into **Bamboysan LLM Runtime COLAB** Cell 1 for zero-copy GPU deployment, Dual Mode API + Open WebUI serving, and live telemetry.

---

## Google Drive Workspace Layout

By default, persistent files are stored under `/content/drive/MyDrive/AI_LLM_Workspace`:

```text
AI_LLM_Workspace/
|-- chat_history/librechat_json/   # Incremental LibreChat JSON conversation exports
|-- librechat_data/                # Admin credentials, security keys, uploads, 2-gen MongoDB backups
|-- logs/                          # Persisted state, gateway_usage.json, active_service.json, backup status, diagnostics
|-- models/                        # Used only when STORE_MODELS_IN_DRIVE is enabled
|-- openwebui_data/                # Persistent WEBUI_SECRET_KEY & 2-gen SQLite backups (openwebui_backup*.tar.zst)
|-- outputs/librechat_markdown/    # Incremental LibreChat Markdown conversation exports
|-- security/                      # Persisted API Gateway keys (gateway_api_keys.json)
|-- service_cache/                 # LibreChat build archive & Open WebUI pip wheel cache
```

Live runtime logs (`ollama_server.log`, `gateway_access.log`, `gateway_server.log`, `openwebui_server.log`, `librechat_server.log`, `mongodb.log`, `cloudflared_*.log`, `localhost_run_*.log`, `runtime_heartbeat.log`) are written to local NVMe (`/content/runtime_logs/`) to avoid Google Drive FUSE I/O latency and are inspected automatically by Cell 3.

---

## Contributor Workflow & CI

The single-file Colab notebook (`Bamboysan_LLM_Runtime_COLAB.ipynb`) is deterministically bundled from modular sources under `src/colab_runtime/`:

```text
src/colab_runtime/
|-- cell0_overview.md       # Cell 0: Markdown overview
|-- cell1_engine.py         # Cell 1: Ollama Engine & Model Manager
|-- cell2_gateway.py        # Cell 2: Unified Gateway, Open WebUI, LibreChat, Dual Mode & Tunnels
|-- cell3_diagnostics.py    # Cell 3: Telemetry, Warm-Up Dual-TTFT Benchmark & Diagnostics
```

Edit files in `src/colab_runtime/`, rebuild the notebook, and run both checks before submitting a pull request:

```bash
python scripts/build_notebook.py
python scripts/build_notebook.py --check
python scripts/validate_notebook.py
```

Every push and pull request runs both `python scripts/build_notebook.py --check` and `python scripts/validate_notebook.py` on GitHub Actions across Python `3.11` and `3.13`.

---

## Documentation

- [API Gateway Usage & IDE Presets](docs/API_USAGE.md) -- Authentication headers, rate limits, 3-stage `THINKING_MODE` pass-through, streaming-first IDE configs (Cline/Roo Code, Continue.dev, OpenCode, Aider, OpenAI SDK, cURL).
- [Open WebUI Operations Guide](docs/OPENWEBUI_GUIDE.md) -- Fast startup, native `<think>` bubbles, Gateway `:11435` wiring, and 2-generation Drive SQLite backups.
- [LibreChat Operations Guide](docs/LIBRECHAT_GUIDE.md) -- Admin management, 2-generation MongoDB backup recovery, upgrades, and Markdown/JSON exports.
- [Cloudflare Named Tunnel Setup Guide](docs/CLOUDFLARE_TUNNEL.md) -- Permanent custom domain setup (including Dual Mode).
- [Security Policy](SECURITY.md) -- Credential handling, `MASK_API_KEY_IN_OUTPUT`, and key rotation.
- [Contributing Guide](CONTRIBUTING.md) -- Modular `src/` development workflow and validation standards.
- [Changelog](CHANGELOG.md) -- Complete release history.

---

## License

This project is licensed under the [MIT License](LICENSE).
