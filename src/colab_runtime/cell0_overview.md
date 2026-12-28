# Bamboysan LLM Runtime COLAB

[![GitHub Repository](https://img.shields.io/badge/GitHub-Bamboysan--LLM--Runtime--COLAB-181717?style=flat&logo=github)](https://github.com/bamboysan/Bamboysan-LLM-Runtime-COLAB)

Managed Ollama LLM runtime environment for Google Colab, engineered for production inference, authenticated OpenAI-compatible API serving, Open WebUI hosting, and Dual Mode simultaneous API + Open WebUI serving.

---

### Workflow Overview

**Stage 1 -- Cell 1: Ollama Engine & Model Manager**
- Initializes Google Drive workspace, inspects GPU hardware, and runs hybrid-aware VRAM fit analysis.
- Optimizes the Ollama server (Flash Attention, `q8_0` KV Cache, `Auto (Fit VRAM)` / `Default` native / fixed context length, VRAM preloading).
- Defaults to `Model Default (Native)` (preserving each model's own sampling and client overrides) with optional `Custom (Manual)` overrides (including `presence_penalty` and `frequency_penalty`), `THINKING_MODE` control, `num_gpu`, `num_batch`, `num_predict`, and `SYSTEM_PROMPT`, plus universal model downloads (Ollama, single/sharded GGUF with zero-copy import, and Safetensors).

**Stage 2 -- Cell 2: Service Gateway**
- Always routes inference through the local authenticated **API Gateway** (`127.0.0.1:11435`) so `THINKING_MODE` enforcement (with 3-stage HTTP 400 fallback) and categorized error metrics (`4xx`/`5xx`/`499`/`429`) apply uniformly across external API clients and Open WebUI.
- **URL Tunnel (API Only)**: Public HTTPS endpoint via TryCloudflare (with automatic `localhost.run` SSH fallback on HTTP 429), `localhost.run`, Cloudflare Named Tunnel, or Ngrok, with API key auth, per-key rate limiting, optional `MASK_API_KEY_IN_OUTPUT`, and streaming-first client snippets.
- **Open WebUI (Chat + Thinking UI)**: Lightweight chat interface on port `3000` running in an isolated Python 3.12 virtual environment with collapsible `<think>` reasoning bubbles, reliable first-boot admin signup, rate-limit-exempt internal gateway auth, and resilient 2-generation Google Drive SQLite backups.
- **Dual Mode (API Tunnel + Open WebUI)**: Runs the public API Tunnel (`:11435`) and Open WebUI (`:3000`) simultaneously on independent auto-reconnecting tunnels.

**Stage 3 -- Cell 3: Telemetry, Benchmark & Diagnostics (Optional)**
- Inspects live service health (Ollama, Gateway, Open WebUI, tunnels, watchdog, SQLite backups), active `PARAMETER_MODE` & `THINKING_MODE`, GPU telemetry, VRAM vs CPU offload split (`/api/ps`), and categorized per-key API Gateway usage metrics (including `webui-internal`).
- Runs warm-up-stabilized inference benchmarks with dual TTFT (`First Token / Thinking` vs `First Answer`), `prompt tok/s`, and `eval tok/s`, displays recent service logs, and exports sanitized JSON diagnostics reports to Google Drive.

---

### Quick Start & Security

- **GPU Runtime**: Ensure `Runtime -> Change runtime type` is set to a GPU accelerator before running Cell 1.
- **Secure Credentials**: Store `HF_TOKEN`, `CF_TUNNEL_TOKEN`, and `NGROK_AUTH_TOKEN` in **Colab Secrets** so credentials are never saved inside the notebook file.
- **Context & Streaming**: `Auto (Fit VRAM)` selects the largest safe context tier for your GPU (hybrid-attention aware with VRAM-proportional CPU-offload caps), while `Default` unlocks each model's full native context. Over TryCloudflare / Cloudflare tunnels, enable `stream: true` in clients to avoid idle timeouts during long thinking chains.
