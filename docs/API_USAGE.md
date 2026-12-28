# API Gateway Usage & IDE Integrations

In **Bamboysan LLM Runtime COLAB**, the built-in aiohttp **API Gateway** (`127.0.0.1:11435`) always fronts the local Ollama server (`127.0.0.1:11434`) across every service mode (`URL Tunnel (API Only)`, `Open WebUI (Chat + Thinking UI)`, and `Dual Mode (API Tunnel + Open WebUI)`). All external API traffic and internal Web UI traffic receives consistent authentication, rate limiting, `THINKING_MODE` enforcement, zero-buffer streaming, and categorized usage accounting.

---

## Authentication & Output Masking

Pass your API key using either header:

- `Authorization: Bearer <API_KEY>` (OpenAI standard)
- `X-API-Key: <API_KEY>`

Keys are stored persistently in Google Drive under `AI_LLM_Workspace/security/gateway_api_keys.json`. To issue multiple keys for different clients, enter comma-separated keys in `CUSTOM_API_KEYS`.

Enable **`MASK_API_KEY_IN_OUTPUT = True`** in Cell 2 Section 3 when recording demos or taking screenshots: keys are masked (`sk-2dfb...0aeb`) across Cell 2's report and copy-paste snippets while printing the Drive path to the full key file.

---

## Endpoints

| Path | Auth Required | Description |
| :--- | :--- | :--- |
| `GET /healthz` | No | Gateway liveness check (`{"status": "ok", "auth": true, "rate_limit_rpm": 60, "thinking_mode": "Auto (Model Default)"}`) |
| `GET /metrics` | Yes (or localhost) | Live per-key request, categorized error (`err_4xx`, `err_5xx`, `err_disconnect`, `rate_limited_429`), latency, and token metrics |
| `GET /v1/models` | Yes | OpenAI-compatible list of installed models |
| `POST /v1/chat/completions` | Yes | OpenAI-compatible chat completions (streaming & non-streaming) |
| `POST /v1/embeddings` | Yes | OpenAI-compatible embeddings |
| `POST /api/chat`, `/api/generate`, `/api/tags` | Yes | Full native Ollama REST API |

---

## Rate Limiting

Configure `RATE_LIMIT_RPM` in Cell 2 (`0` disables rate limiting). Enforcement uses a 60-second sliding window per API key. Responses include:

- `X-RateLimit-Limit`: Configured requests per minute
- `X-RateLimit-Remaining`: Remaining requests in the current 60-second window
- `HTTP 429 Too Many Requests` with `Retry-After` header and OpenAI-formatted JSON error body when exceeded

---

## Thinking Mode Pass-Through (`THINKING_MODE`)

Set `THINKING_MODE` in Cell 1 Section 2 before launching Cell 2 (applies uniformly to external API clients and Open WebUI):

- **`Auto (Model Default)`**: Request JSON bodies are forwarded untouched.
- **`Thinking ON (Full Reasoning)`** / **`Thinking OFF (Fast Direct)`**:
  - **Ollama native** (`/api/chat`, `/api/generate`): injects `"think": true/false` when `"think"` is absent; retries unmodified on HTTP `400`.
  - **OpenAI-compatible** (`/v1/chat/completions`): executes a **3-stage HTTP `400` fallback chain** when the client did not send `"think"`, `"reasoning_effort"`, or `"chat_template_kwargs.enable_thinking"`:
    1. Attempt 1: `{"think": default_think, "chat_template_kwargs": {..., "enable_thinking": default_think}}`
    2. Attempt 2 (if Attempt 1 returns `400`): `{"think": default_think}` only (without `chat_template_kwargs`)
    3. Attempt 3 (if Attempt 2 returns `400`): original unmodified request body
  - **Client Override Priority**: Explicit client thinking fields are never overwritten.
  - **Reasoning Preservation**: Streaming SSE (`text/event-stream`) and JSON responses pass through untouched without stripping `reasoning_content` or `thinking`.

---

## Streaming & Cloudflare Idle Timeout

TryCloudflare and Cloudflare tunnels enforce an idle read timeout (about 100 seconds) on non-streaming requests. Reasoning models with long `<think>` chains can exceed 100 seconds before emitting a complete JSON response, causing Cloudflare `524` timeouts and `disc/499` gateway disconnects. Always enable **`"stream": true`** in every IDE, coding agent, SDK, and cURL request.

---

## Copy-Paste Client & IDE Presets (Streaming Enabled)

When using coding agents or modern reasoning models, keep **`PARAMETER_MODE = "Model Default (Native)"`** and **`DEFAULT_CONTEXT_LENGTH = "Auto (Fit VRAM)"`** in Cell 1.

### 1. Cline / Roo Code (VS Code)

Configure in Cline / Roo Code Provider Settings:

- **API Provider**: `OpenAI Compatible`
- **Base URL**: `https://your-endpoint/v1`
- **API Key**: `sk-your-api-key`
- **Model ID**: Exact tag shown as `Default model` in Cell 2 (e.g. `your-model:tag`)
- **Streaming**: Enabled by default (`stream: true`)

Or paste into custom OpenAI-compatible provider JSON:

```json
{
  "apiProvider": "openai",
  "openAiBaseUrl": "https://your-endpoint/v1",
  "openAiApiKey": "sk-your-api-key",
  "openAiModelId": "your-model:tag",
  "openAiStreamingEnabled": true
}
```

### 2. Continue.dev (`~/.continue/config.yaml`)

```yaml
name: Bamboysan Colab Runtime
version: 1.0.0
schema: v1
models:
  - name: Colab LLM
    provider: openai
    model: your-model:tag
    apiBase: https://your-endpoint/v1
    apiKey: sk-your-api-key
    defaultCompletionOptions:
      stream: true
    roles:
      - chat
      - edit
      - apply
```

### 3. OpenCode (`opencode.json`)

```json
{
  "$schema": "https://opencode.ai/config.json",
  "provider": {
    "bamboysan-colab": {
      "npm": "@ai-sdk/openai-compatible",
      "name": "Bamboysan Colab",
      "options": {
        "baseURL": "https://your-endpoint/v1",
        "apiKey": "sk-your-api-key",
        "stream": true
      },
      "models": {
        "your-model:tag": {
          "name": "your-model:tag"
        }
      }
    }
  }
}
```

### 4. Aider (CLI)

Aider streams by default (`--stream`). Configure environment variables and launch:

```bash
export OPENAI_API_BASE="https://your-endpoint/v1"
export OPENAI_API_KEY="sk-your-api-key"
aider --stream --model openai/your-model:tag
```

### 5. OpenAI Python SDK (Streaming)

```python
from openai import OpenAI

client = OpenAI(
    base_url="https://your-endpoint/v1",
    api_key="sk-your-api-key",
)

# stream=True prevents Cloudflare ~100s idle timeouts during long thinking chains
stream = client.chat.completions.create(
    model="your-model:tag",
    stream=True,
    messages=[{"role": "user", "content": "Summarize REST API best practices."}],
)
for chunk in stream:
    delta = chunk.choices[0].delta
    if getattr(delta, "content", None):
        print(delta.content, end="", flush=True)
```

### 6. cURL (Streaming)

```bash
curl -N https://your-endpoint/v1/chat/completions \
  -H "Authorization: Bearer sk-your-api-key" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "your-model:tag",
    "stream": true,
    "messages": [{"role": "user", "content": "Hello"}]
  }'
```

---

## Usage Telemetry & Error Breakdown

Aggregated per-key metrics are flushed every 15 seconds (and on clean shutdown) to:

```text
<DRIVE_WORKSPACE>/logs/gateway_usage.json
```

Each masked key tracks `requests`, `errors`, `err_4xx` (`400`-`498` excluding `429`), `err_5xx` (`500`-`599`), `err_disconnect` (`499` client disconnect or Cloudflare idle timeout), `rate_limited_429`, `prompt_tokens`, `completion_tokens`, and `avg_latency_s`. Raw keys are never written to metrics files; each key is represented by a masked identifier (`sk-xxx...xxxx#<sha256_prefix>`). Run **Cell 3** to inspect live usage metrics directly in Colab.
