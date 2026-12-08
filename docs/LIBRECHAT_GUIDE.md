# LibreChat Operations Guide

When `SELECT_SERVICE = "LibreChat Web UI"` is active in Cell 2, **Bamboysan LLM Runtime COLAB** provisions MongoDB locally, builds or restores LibreChat from Drive cache, wires your local Ollama endpoint automatically, and synchronizes all chat data to Google Drive.

---

## Admin Account & Security

- Leave `LIBRECHAT_PASSWORD` blank on first run to generate a cryptographically secure random password stored in `<DRIVE_WORKSPACE>/librechat_data/admin_credentials.json`.
- Subsequent runs reuse the stored password automatically. If you enter a new password in `LIBRECHAT_PASSWORD`, Cell 2 updates the bcrypt hash in MongoDB automatically.
- With `ALLOW_PUBLIC_REGISTRATION = False` (default), registration opens temporarily only to create the initial admin user, then LibreChat automatically reloads with registration closed.
- Security keys (`CREDS_KEY`, `CREDS_IV`, `JWT_SECRET`, `JWT_REFRESH_SECRET`) are generated once and persisted in `librechat_data/security_keys.json` so sessions and stored secrets remain valid across Colab runtimes.

---

## 2-Generation Database Backups & Recovery

MongoDB runs on fast local NVMe (`/content/mongodb_data`) for low latency and is backed up periodically (`SYNC_INTERVAL_SEC`) as well as cleanly on service stop:

1. Acquires a consistent snapshot via `fsync(lock=True)`.
2. Compresses `/content/mongodb_data` locally with `zstd` (excluding `mongod.lock` and `diagnostic.data`).
3. Releases the lock (`fsyncUnlock`).
4. Rotates the existing `mongodb_backup.tar.zst` to `mongodb_backup.prev.tar.zst`.
5. Atomically writes the new archive to `librechat_data/mongodb_backup.tar.zst` and updates `logs/librechat_backup_status.json`.

On a fresh Colab session, Cell 2 verifies `mongodb_backup.tar.zst` integrity using `tar -I zstd -tf`. If the primary archive is damaged, it automatically falls back to `mongodb_backup.prev.tar.zst`.

---

## Conversation Exports & Persistent Uploads

- **Markdown Exports**: `<DRIVE_WORKSPACE>/outputs/librechat_markdown/`
- **JSON History**: `<DRIVE_WORKSPACE>/chat_history/librechat_json/`
- **Uploaded Images & Files**: Symlinked persistently to `librechat_data/uploads` and `librechat_data/files`.
- Exports are incremental: only conversations whose `updatedAt` timestamp has changed are re-written.

---

## Upgrading LibreChat

Initial builds take roughly 3-6 minutes and are cached in `service_cache/librechat_build_cache.tar.zst` (excluding `.env` and `librechat.yaml`). Subsequent Colab sessions restore from cache in seconds.

To upgrade to the newest stable LibreChat release tag, enable `UPGRADE_LIBRECHAT = True` in Cell 2 and run the cell once, then turn it back off for normal startups.
