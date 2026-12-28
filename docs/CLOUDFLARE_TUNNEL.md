# Cloudflare Named Tunnel Setup Guide

Using a **Cloudflare Named Tunnel** lets you expose your Google Colab API Gateway, Open WebUI, or LibreChat Web UI on a **permanent custom domain** (for example `https://api.yourdomain.com` or `https://chat.yourdomain.com`) for free, with no random URL changes between sessions, no TryCloudflare HTTP `429` rate limits, and no interstitial browser warnings.

---

## Prerequisites

- A domain managed by Cloudflare DNS (free plan is sufficient).
- Access to the [Cloudflare Zero Trust Dashboard](https://one.dash.cloudflare.com/).

---

## Step-by-Step Configuration

1. Open **Cloudflare Zero Trust** -> **Networks** -> **Tunnels** -> **Create a tunnel**.
2. Choose **Cloudflared** as the connector type and give the tunnel a name (for example `bamboysan-colab`).
3. On the connector installation page, copy the **Tunnel Token** (the long string following `--token`).
4. In Google Colab, open the **Secrets** sidebar, add a secret named `CF_TUNNEL_TOKEN`, paste the token, and enable notebook access.
5. Back in the Cloudflare Tunnel configuration, open the **Public Hostname** tab and add a hostname pointing to the exact local origin port used by Cell 2:

| Cell 2 Service | Recommended Subdomain | Local Origin URL |
| :--- | :--- | :--- |
| `URL Tunnel (API Only)` | `api.yourdomain.com` | `http://127.0.0.1:11435` |
| `Open WebUI (Fast Chat + Thinking UI)` | `chat.yourdomain.com` | `http://127.0.0.1:8080` |
| `LibreChat Web UI (Enterprise + MongoDB)` | `chat.yourdomain.com` | `http://127.0.0.1:3080` |
| `Dual Mode (API Tunnel + Open WebUI)` | `chat.yourdomain.com` (Web UI) + `api.yourdomain.com` (API) | `:8080` (Web UI) and `:11435` (API) |
| `Dual Mode (API Tunnel + LibreChat)` | `chat.yourdomain.com` (Web UI) + `api.yourdomain.com` (API) | `:3080` (Web UI) and `:11435` (API) |

> **Note**: Cell 2 always runs the unified **API Gateway** on `http://127.0.0.1:11435` (even if API key auth and rate limiting are disabled) so `THINKING_MODE` and categorized usage metrics remain active. Point API Public Hostnames to `:11435`, not `:11434`.

6. In Cell 2 of `Bamboysan_LLM_Runtime_COLAB.ipynb`:
   - Set `TUNNEL_METHOD` to `Cloudflare Named Tunnel (Custom Domain)`.
   - Leave `CF_TUNNEL_TOKEN` blank (read automatically from Colab Secrets).
   - Set `CF_CUSTOM_DOMAIN` to your primary public URL (e.g. `https://api.yourdomain.com` or `https://chat.yourdomain.com`).
   - Keep `ENABLE_TUNNEL_WATCHDOG = True` for automatic 45-second reconnect monitoring.
7. Run Cell 2. Your custom domain will automatically route to your Colab runtime and remain identical across future Colab sessions.

---

## Dual Mode & Switching Services

With a single Cloudflare Named Tunnel, you can configure multiple Public Hostnames simultaneously:

- `api.yourdomain.com` -> `http://127.0.0.1:11435`
- `chat.yourdomain.com` -> `http://127.0.0.1:8080` (for Open WebUI) or `http://127.0.0.1:3080` (for LibreChat)

In **Dual Mode**, Cell 2 binds your Cloudflare Named Tunnel to the primary Web UI port and also opens a free companion `TryCloudflare` (with `localhost.run` fallback) URL for the API endpoint. If you configured both hostnames on your Cloudflare Tunnel, both custom domains (`chat.yourdomain.com` and `api.yourdomain.com`) work simultaneously!

---

## Streaming & Idle Timeout

Cloudflare enforces an HTTP idle read timeout (about 100 seconds) on non-streaming requests. Always enable **`stream: true`** in coding agents, IDEs, and OpenAI SDK clients so long `<think>` reasoning chains stream tokens continuously without triggering `524`/`499` disconnects.
