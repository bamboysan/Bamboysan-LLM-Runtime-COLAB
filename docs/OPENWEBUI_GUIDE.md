# Open WebUI Operations Guide

**Open WebUI** provides a fast, lightweight modern web chat interface on port `8080` with native collapsible `<think>...</think>` reasoning bubbles, no external database daemon overhead, and no Node.js frontend compilation step.

---

## Quick Launch

1. Complete **Cell 1** (download/load your model and choose your desired `THINKING_MODE`).
2. In **Cell 2**, select one of:
   - **`Open WebUI (Chat + Thinking UI)`** -- Web UI only.
   - **`Dual Mode (API Tunnel + Open WebUI)`** -- Simultaneous public Web UI + external OpenAI-compatible API endpoint (`:11435`) on two independent tunnels.
3. Run **Cell 2** and open the generated `Web UI URL`.

First-time installation sets up an isolated **Python 3.12** virtual environment at `/content/openwebui_venv` managed by `uv` (`--python 3.12 --seed`) strictly on Colab's local NVMe (`/content/uv_cache`, `/content/uv_python`, `/content/pip_cache`). This keeps Open WebUI completely immune to Colab host Python 3.13 upgrades, Google Drive FUSE POSIX lock errors, `UV_SYSTEM_PYTHON` warnings, and missing Ubuntu `ensurepip` packages (falling back cleanly to seeded `pip` or `virtualenv`, never `python -m venv`). When `CACHE_BUILD_IN_DRIVE = True`, the local NVMe wheel cache is optionally synced as a compressed archive at `AI_LLM_Workspace/service_cache/openwebui_uv_cache.tar.zst` so subsequent Colab sessions start much faster.

---

## Unified Gateway Routing, `ENABLE_PERSISTENT_CONFIG=false` & `THINKING_MODE`

Open WebUI is wired strictly through the local **API Gateway** (`http://127.0.0.1:11435/v1`) rather than directly to Ollama (`11434`):

- `ENABLE_OPENAI_API=true`
- `OPENAI_API_BASE_URL=http://127.0.0.1:11435/v1`
- `OPENAI_API_KEY=<per-session internal gateway key>`
- `ENABLE_PERSISTENT_CONFIG=false` (prevents `webui.db` restored from Google Drive from caching stale API keys, `WEBUI_NAME`, or `ENABLE_SIGNUP` across sessions)
- `ENABLE_INITIAL_ADMIN_SIGNUP=true` (guarantees first-boot Admin account registration succeeds on a fresh empty `webui.db` even when `ENABLE_SIGNUP=false`)
- `ENABLE_OLLAMA_API=false` and `OLLAMA_BASE_URL=""` (prevents duplicate model listings and ensures no request bypasses the gateway)

Because all chat traffic flows through port `11435` using a dedicated per-session `GATEWAY_INTERNAL_KEY`:

- Cell 1's **`THINKING_MODE`** (`Auto (Model Default)`, `Thinking ON (Full Reasoning)`, or `Thinking OFF (Fast Direct)`) applies automatically to every Open WebUI conversation, with 3-stage HTTP `400` fallback for non-thinking models.
- Web UI traffic is **exempt from `RATE_LIMIT_RPM`** and never steals quota from external IDE/coding agents in Dual Mode.
- Usage, latencies, and categorized error metrics (`4xx`/`5xx`/`499`) are tracked cleanly under `"webui-internal"` in `logs/gateway_usage.json` and displayed alongside external keys in **Cell 3**.
- Reasoning tokens (`reasoning_content` / `<think>...</think>`) stream untouched through the gateway and render natively inside Open WebUI's collapsible reasoning panel.

---

## Accounts, Branding & Security

- **First-User Admin Registration (`ENABLE_INITIAL_ADMIN_SIGNUP=true`)**: On first boot with an empty `webui.db`, visit the Web UI URL and register the initial account. Because `ENABLE_INITIAL_ADMIN_SIGNUP=true` is set alongside `ENABLE_PERSISTENT_CONFIG=false`, initial Admin creation always succeeds even when `ALLOW_PUBLIC_REGISTRATION = False` (`ENABLE_SIGNUP=false`).
- **`ALLOW_PUBLIC_REGISTRATION`** (`False` by default): Maps to `ENABLE_SIGNUP`. When `False`, additional users cannot self-register after the Admin account exists.
- **`APP_TITLE`**: Sets `WEBUI_NAME` displayed in the browser tab and interface header.
- **`WEBUI_SECRET_KEY`**: Automatically generated once and persisted in `AI_LLM_Workspace/openwebui_data/secret_key.txt` so user sessions remain valid across Colab restarts.

---

## Google Drive SQLite Persistence (Zero FUSE Locks)

Running SQLite directly over Google Drive FUSE causes locking errors and high latency. Instead, Cell 2 runs Open WebUI on Colab's fast local NVMe (`/content/openwebui_data`) and persists state safely to Google Drive:

1. **Online SQLite Snapshot**: Every `SYNC_INTERVAL_SEC` seconds (and automatically when stopping/switching services), Cell 2 snapshots `webui.db` using Python's `sqlite3.Connection.backup()` API so active WAL transactions are never corrupted.
2. **2-Generation Rotation**: Compresses the snapshot into `openwebui_backup.tar.zst` while rotating the previous verified archive to `openwebui_backup.prev.tar.zst` under `AI_LLM_Workspace/openwebui_data/`.
3. **Integrity-Verified Restore**: On future Colab sessions, Cell 2 validates the archive with `tar -I zstd -tf` and falls back to `openwebui_backup.prev.tar.zst` automatically if needed.
4. **Telemetry**: Backup timestamps, sizes, and generation counts are saved to `AI_LLM_Workspace/logs/openwebui_backup_status.json` and inspected by **Cell 3**.

---

## Troubleshooting

- **Slow first boot**: Open WebUI runs Alembic database migrations on initial startup (15-45s). Cell 2 waits up to 180 seconds on `/health`.
- **Inspect live logs**: Enable `SHOW_RECENT_LOGS = True` in **Cell 3** to view `openwebui_server.log` and `gateway_server.log`.
- **Reset Open WebUI database**: Remove `AI_LLM_Workspace/openwebui_data/openwebui_backup*.tar.zst` from Google Drive and re-run Cell 2.
