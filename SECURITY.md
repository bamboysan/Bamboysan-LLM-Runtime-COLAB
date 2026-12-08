# Security Policy

## Credential Hygiene

Bamboysan LLM Runtime COLAB is designed so sensitive tokens never need to be stored inside the `.ipynb` file:

1. **Colab Secrets**: Store `HF_TOKEN`, `CF_TUNNEL_TOKEN`, and `NGROK_AUTH_TOKEN` in Google Colab's built-in **Secrets** store and leave the corresponding form fields empty.
2. **Environment-Only Tunnel Tokens**: Cloudflare Named Tunnel tokens are passed to `cloudflared` via the `TUNNEL_TOKEN` environment variable rather than command-line flags, preventing exposure in process listings.
3. **API Gateway Protection**: Keep `ENABLE_API_KEY_AUTH = True` when exposing `URL Tunnel`. Keys are generated using `secrets.token_hex(24)`, stored in your private Google Drive workspace under `security/gateway_api_keys.json`, and verified with constant-time `hmac.compare_digest`.
4. **Key Rotation**: Enable `ROTATE_API_KEY = True` and re-run Cell 2 at any time to issue a fresh key and invalidate the previous one.
5. **LibreChat Isolation**: Keep `ALLOW_PUBLIC_REGISTRATION = False` so public registration closes immediately after your admin account is provisioned. LibreChat build caches exclude `.env` and `librechat.yaml` by design.
6. **Sanitized Diagnostics**: Metrics files (`gateway_usage.json`) and diagnostics exports (`diagnostics_*.json`) only record masked key identifiers and never write raw API keys or passwords.

## Reporting a Vulnerability

If you discover a security issue in this repository, please open a private security advisory on GitHub rather than posting exploit details in a public issue.
