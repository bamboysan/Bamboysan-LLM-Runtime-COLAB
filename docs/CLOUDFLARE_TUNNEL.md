# Cloudflare Named Tunnel Setup Guide

Using a **Cloudflare Named Tunnel** lets you expose your Google Colab API Gateway or LibreChat Web UI on a **permanent custom domain** (for example `https://api.yourdomain.com` or `https://chat.yourdomain.com`) for free, with no random URL changes between sessions and no interstitial browser warnings.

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
| `URL Tunnel` (API Key Auth or Rate Limit enabled) | `api.yourdomain.com` | `http://127.0.0.1:11435` |
| `URL Tunnel` (API Key Auth and Rate Limit both disabled) | `api.yourdomain.com` | `http://127.0.0.1:11434` |
| `LibreChat Web UI` | `chat.yourdomain.com` | `http://127.0.0.1:3080` |

6. In Cell 2 of `Bamboysan_LLM_Runtime_COLAB.ipynb`:
   - Set `TUNNEL_METHOD` to `Cloudflare Named Tunnel (Custom Domain)`.
   - Leave `CF_TUNNEL_TOKEN` blank (read automatically from Colab Secrets).
   - Set `CF_CUSTOM_DOMAIN` to your public URL (e.g. `https://api.yourdomain.com`).
   - Keep `ENABLE_TUNNEL_WATCHDOG = True` for automatic 45-second reconnect monitoring.
7. Run Cell 2. Your custom domain will automatically route to your Colab runtime and remain identical across future Colab sessions.

---

## Switching Between URL Tunnel and LibreChat

If you want to switch between `URL Tunnel` and `LibreChat Web UI` using the same tunnel, configure two Public Hostnames on the same Cloudflare Tunnel:

- `api.yourdomain.com` -> `http://127.0.0.1:11435`
- `chat.yourdomain.com` -> `http://127.0.0.1:3080`

Then update `SELECT_SERVICE` and `CF_CUSTOM_DOMAIN` in Cell 2 whenever you switch services.
