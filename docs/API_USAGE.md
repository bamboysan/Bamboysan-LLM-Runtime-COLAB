# API Gateway Usage & Integration

When `SELECT_SERVICE = "URL Tunnel"` is active in Cell 2, the built-in aiohttp **API Gateway** (port `11435`) fronts the local Ollama server (`127.0.0.1:11434`) with authentication, rate limiting, `THINKING_MODE` pass-through, zero-buffer streaming, and categorized per-key usage accounting.

---

## Authentication

Pass your API key using either header:

- `Authorization: Bearer <API_KEY>` (OpenAI standard)
- `X-API-Key: <API_KEY>`

Keys are stored persistently in Google Drive under `AI_LLM_Workspace/security/gateway_api_keys.json`. To issue multiple keys for different clients, enter comma-separated keys in `CUSTOM_API_KEYS`.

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

Set `THINKING_MODE` in Cell 1 Section 3 before launching Cell 2:

- **`Auto (Model Default)`**: Request JSON bodies are forwarded untouched.
- **`Thinking ON (Full Reasoning)`** / **`Thinking OFF (Fast Direct)`**:
  - For Ollama native `/api/chat` and `/api/generate`: injects `"think": true/false` only when `"think"` is absent.
  - For OpenAI-compatible `/v1/chat/completions`: injects `"think": true/false` and merges `"chat_template_kwargs": {"enable_thinking": true/false}` only when the client did not send `"think"`, `"reasoning_effort"`, or `"chat_template_kwargs.enable_thinking"`.
  - **Client Override Priority**: Explicit client thinking fields are never overwritten.
  - **Automatic Fallback**: If upstream Ollama responds `HTTP 400` on a model that rejects thinking keys, the gateway automatically retries once with the original unmodified body.
  - **Reasoning Preservation**: Streaming SSE (`text/event-stream`) and JSON responses are forwarded untouched without stripping `reasoning_content` or `thinking` fields.

---

## Streaming & Cloudflare Idle Timeout

TryCloudflare and Cloudflare tunnels enforce an idle read timeout (about 100 seconds) on non-streaming requests. Reasoning models with long `<think>` chains can exceed 100 seconds before emitting a complete JSON response, causing Cloudflare `524` timeouts and `disc/499` gateway disconnects. Always set **`"stream": true`** in coding agents, IDEs, cURL, and SDK clients.

---

## Client Examples

### cURL (Streaming)

```bash
curl -N https://your-endpoint/v1/chat/completions \
  -H "Authorization: Bearer sk-your-api-key" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "your-model:tag",
    "messages": [{"role": "user", "content": "Hello"}],
    "stream": true
  }'
```

### Python (OpenAI SDK, Streaming)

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

### Node.js / TypeScript (OpenAI SDK, Streaming)

```ts
import OpenAI from "openai";

const client = new OpenAI({
  baseURL: "https://your-endpoint/v1",
  apiKey: "sk-your-api-key",
});

const stream = await client.chat.completions.create({
  model: "your-model:tag",
  stream: true,
  messages: [{ role: "user", content: "Hello" }],
});
for await (const chunk of stream) {
  process.stdout.write(chunk.choices[0]?.delta?.content ?? "");
}
```

### Usage Telemetry & Error Breakdown

Aggregated per-key metrics are flushed every 15 seconds (and on clean shutdown) to:

```text
<DRIVE_WORKSPACE>/logs/gateway_usage.json
```

Each masked key tracks `requests`, `errors`, `err_4xx` (`400`-`498` excluding `429`), `err_5xx` (`500`-`599`), `err_disconnect` (`499` client disconnect or Cloudflare idle timeout), `rate_limited_429`, `prompt_tokens`, `completion_tokens`, and `avg_latency_s`. Raw keys are never written to metrics files; each key is represented by a masked identifier (`sk-xxx...xxxx#<sha256_prefix>`). Run **Cell 3** to inspect live usage metrics directly in Colab.

---

## Coding Agent & IDE Integrations

When using an AI coding agent or modern reasoning model, keep **`PARAMETER_MODE = "Model Default (Native)"`** in Cell 1 so the model uses its native sampling defaults and honors per-request client overrides, keep **`DEFAULT_CONTEXT_LENGTH = "Auto (Fit VRAM)"`** (or `"Default"` when your GPU has ample headroom), set **`THINKING_MODE`** as desired, and ensure streaming is enabled in your client.

### Cline / Roo Code (VS Code)

- **API Provider**: `OpenAI Compatible`
- **Base URL**: `https://your-endpoint/v1`
- **API Key**: `sk-your-api-key`
- **Model ID**: Exact tag shown as `Default model` in Cell 2 (e.g. `your-model:tag`)

### Continue (`~/.continue/config.yaml`)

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
    roles:
      - chat
      - edit
      - apply
```

### OpenCode (`opencode.json`)

```json
{
  "$schema": "https://opencode.ai/config.json",
  "provider": {
    "bamboysan-colab": {
      "npm": "@ai-sdk/openai-compatible",
      "name": "Bamboysan Colab",
      "options": {
        "baseURL": "https://your-endpoint/v1",
        "apiKey": "sk-your-api-key"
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

### Aider (CLI)

```bash
export OPENAI_API_BASE="https://your-endpoint/v1"
export OPENAI_API_KEY="sk-your-api-key"
aider --model openai/your-model:tag
```
