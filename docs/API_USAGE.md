# API Gateway Usage & Integration

When `SELECT_SERVICE = "URL Tunnel"` is active in Cell 2, the built-in aiohttp **API Gateway** (port `11435`) fronts the local Ollama server (`127.0.0.1:11434`) with authentication, rate limiting, zero-buffer streaming, and per-key usage accounting.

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
| `GET /healthz` | No | Gateway liveness check (`{"status": "ok", "auth": true, "rate_limit_rpm": 60}`) |
| `GET /metrics` | Yes (or localhost) | Live per-key request, error, 429, latency, and token metrics |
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

## Client Examples

### cURL

```bash
curl https://your-endpoint/v1/chat/completions \
  -H "Authorization: Bearer sk-your-api-key" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "your-model:tag",
    "messages": [{"role": "user", "content": "Hello"}],
    "stream": true
  }'
```

### Python (OpenAI SDK)

```python
from openai import OpenAI

client = OpenAI(
    base_url="https://your-endpoint/v1",
    api_key="sk-your-api-key",
)

response = client.chat.completions.create(
    model="your-model:tag",
    messages=[{"role": "user", "content": "Summarize REST API best practices."}],
)
print(response.choices[0].message.content)
```

### Node.js / TypeScript (OpenAI SDK)

```ts
import OpenAI from "openai";

const client = new OpenAI({
  baseURL: "https://your-endpoint/v1",
  apiKey: "sk-your-api-key",
});

const completion = await client.chat.completions.create({
  model: "your-model:tag",
  messages: [{ role: "user", content: "Hello" }],
});
console.log(completion.choices[0].message.content);
```

### Usage Telemetry

Aggregated per-key metrics are flushed every 15 seconds (and on clean shutdown) to:

```text
<DRIVE_WORKSPACE>/logs/gateway_usage.json
```

Raw keys are never written to metrics files; each key is represented by a masked identifier (`sk-xxx...xxxx#<sha256_prefix>`). Run **Cell 3** to inspect live usage metrics directly in Colab.

---

## Coding Agent & IDE Integrations

When using an AI coding agent, select **`PARAMETER_PRESET = "Coding Agent"`** in Cell 1 (`temperature=0.15`, `top_p=0.85`, `top_k=30`, `min_p=0.05`, `repeat_penalty=1.05`, `repeat_last_n=64`) and keep **`DEFAULT_CONTEXT_LENGTH = "Default"`** (or at least `32768`+ if capping VRAM) so tool calls, diffs, and large code files stay accurate.

### Cline / Roo Code (VS Code)

- **API Provider**: `OpenAI Compatible`
- **Base URL**: `https://your-endpoint/v1`
- **API Key**: `sk-your-api-key`
- **Model ID**: Exact tag shown as `Default model` in Cell 2 (e.g. `qwen3-coder:latest`)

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
