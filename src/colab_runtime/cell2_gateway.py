#@title Cell 2 - Service Gateway { display-mode: "form" }
#@markdown **Bamboysan LLM Runtime COLAB** | Launches your selected service (or Dual Mode) behind the unified local API Gateway (`127.0.0.1:11435`) so `THINKING_MODE` and categorized metrics apply consistently across API clients, Open WebUI, and LibreChat. Each run stops previous services cleanly to conserve RAM and VRAM.

#@markdown ---
#@markdown ### 1. Service Selection
#@markdown - `URL Tunnel (API Only)`: Public HTTPS endpoint to the authenticated API Gateway (OpenAI-compatible `/v1` and native Ollama API).
#@markdown - `Open WebUI (Fast Chat + Thinking UI)`: Lightweight chat UI on port `8080` with collapsible `<think>` reasoning bubbles and 2-generation Drive SQLite backups (no MongoDB or Node.js build required).
#@markdown - `LibreChat Web UI (Enterprise + MongoDB)`: Full multi-user chat platform on port `3080` with local MongoDB, managed admin account, 2-generation database backups, and Markdown/JSON Drive exports.
#@markdown - `Dual Mode (API Tunnel + Open WebUI)` / `Dual Mode (API Tunnel + LibreChat)`: Runs BOTH an external API Tunnel (`:11435`) and the selected Web UI simultaneously on independent public tunnels.
SELECT_SERVICE = "URL Tunnel (API Only)" #@param ["URL Tunnel (API Only)", "Open WebUI (Fast Chat + Thinking UI)", "LibreChat Web UI (Enterprise + MongoDB)", "Dual Mode (API Tunnel + Open WebUI)", "Dual Mode (API Tunnel + LibreChat)"]

#@markdown ---
#@markdown ### 2. Public Tunnel & Watchdog
#@markdown - `TryCloudflare`: Free, no token required (random URL per session). Automatically falls back to `localhost.run` on HTTP 429 rate limits.
#@markdown - `localhost.run`: Free no-token, zero-install SSH tunnel (`.lhr.life` HTTPS URL).
#@markdown - `Cloudflare Named Tunnel`: Free permanent custom domain (immune to TryCloudflare 429 limits). In Dual Mode, binds your custom domain to Web UI and opens a free companion tunnel for the API.
#@markdown - `Ngrok`: Provide `NGROK_AUTH_TOKEN` (or Colab Secrets `NGROK_AUTH_TOKEN`). Optional `NGROK_STATIC_DOMAIN` for a fixed URL.
#@markdown - `ENABLE_TUNNEL_WATCHDOG`: Monitors every active tunnel independently in the background and auto-reconnects if dropped.
TUNNEL_METHOD = "TryCloudflare (Free, No Token)" #@param ["TryCloudflare (Free, No Token)", "localhost.run (Free, SSH No Token)", "Cloudflare Named Tunnel (Custom Domain)", "Ngrok (Auth Token Required)", "Both (TryCloudflare + Ngrok)"]
CF_TUNNEL_TOKEN = "" #@param {type:"string"}
CF_CUSTOM_DOMAIN = "" #@param {type:"string"}
NGROK_AUTH_TOKEN = "" #@param {type:"string"}
NGROK_STATIC_DOMAIN = "" #@param {type:"string"}
ENABLE_TUNNEL_WATCHDOG = True #@param {type:"boolean"}

#@markdown ---
#@markdown ### 3. API Security & Rate Limiting
#@markdown - `ENABLE_API_KEY_AUTH`: Requires an API key (`Authorization: Bearer <key>` or `X-API-Key`).
#@markdown - `CUSTOM_API_KEYS`: Leave blank to generate a persistent random API key saved to Drive (`security/`). Separate multiple keys with commas for multi-client access.
#@markdown - `ROTATE_API_KEY`: Generates a new API key and revokes the previous one.
#@markdown - `RATE_LIMIT_RPM`: Maximum requests per minute per API key (`0` = unlimited).
#@markdown - `MASK_API_KEY_IN_OUTPUT`: Masks raw API keys (e.g. `sk-2dfb...0aeb`) in Cell 2 output tables and copy-paste snippets for safe screen sharing or demos.
ENABLE_API_KEY_AUTH = True #@param {type:"boolean"}
CUSTOM_API_KEYS = "" #@param {type:"string"}
ROTATE_API_KEY = False #@param {type:"boolean"}
RATE_LIMIT_RPM = 60 #@param {type:"slider", min:0, max:600, step:10}
MASK_API_KEY_IN_OUTPUT = False #@param {type:"boolean"}

#@markdown ---
#@markdown ### 4. Shared Web UI Settings (Open WebUI & LibreChat)
#@markdown - `APP_TITLE`: Display title applied to both Open WebUI (`WEBUI_NAME`) and LibreChat (`APP_TITLE`).
#@markdown - `ALLOW_PUBLIC_REGISTRATION`: Disabled = admin-only access (Open WebUI allows first-user admin signup then blocks additional registrations; LibreChat closes signup after creating the admin account).
APP_TITLE = "Bamboysan LLM" #@param {type:"string"}
ALLOW_PUBLIC_REGISTRATION = False #@param {type:"boolean"}

#@markdown ---
#@markdown ### 5. LibreChat-Only Settings (Ignored by Open WebUI)
#@markdown - `LIBRECHAT_*`: Managed admin account credentials for LibreChat (leave `LIBRECHAT_PASSWORD` blank to auto-generate and store in Drive).
#@markdown - `CUSTOM_FOOTER`, `UPGRADE_LIBRECHAT`, `AUTO_EXPORT_LIBRECHAT_MD`: Branding footer, release rebuild trigger, and automatic Markdown/JSON conversation exports for LibreChat.
LIBRECHAT_ADMIN_NAME = "Administrator" #@param {type:"string"}
LIBRECHAT_USERNAME = "admin" #@param {type:"string"}
LIBRECHAT_EMAIL = "admin@local.ai" #@param {type:"string"}
LIBRECHAT_PASSWORD = "" #@param {type:"string"}
CUSTOM_FOOTER = "" #@param {type:"string"}
UPGRADE_LIBRECHAT = False #@param {type:"boolean"}
AUTO_EXPORT_LIBRECHAT_MD = True #@param {type:"boolean"}

#@markdown ---
#@markdown ### 6. Caching, Synchronization & Lifecycle
#@markdown - `CACHE_BUILD_IN_DRIVE`: Caches LibreChat build archive and Open WebUI isolated venv wheel cache in Drive for faster startups in future sessions.
#@markdown - `SYNC_INTERVAL_SEC`: Interval between 2-generation database backups (Open WebUI SQLite / LibreChat MongoDB) and conversation exports.
#@markdown - `UNLOAD_VRAM_ON_SWITCH`: Unloads active Ollama models from VRAM when switching services.
#@markdown - `STOP_ALL_SERVICES_ONLY`: Stops all running services and tunnels (leaving Ollama on standby).
CACHE_BUILD_IN_DRIVE = True #@param {type:"boolean"}
SYNC_INTERVAL_SEC = 120 #@param {type:"slider", min:30, max:600, step:30}
UNLOAD_VRAM_ON_SWITCH = False #@param {type:"boolean"}
STOP_ALL_SERVICES_ONLY = False #@param {type:"boolean"}

import gc
import os
import re
import sys
import json
import time
import signal
import shutil
import socket
import secrets
import sqlite3
import importlib.util
import threading
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

APP_NAME = "Bamboysan LLM Runtime COLAB"
OLLAMA_API = "http://127.0.0.1:11434"
STATE_FILE = Path("/content/ollama_workspace_state.json")
SERVICE_PID_FILE = Path("/content/active_service_pids.json")
LOCAL_LOG_DIR = Path("/content/runtime_logs")
LIBRECHAT_DIR = Path("/content/LibreChat")
LOCAL_MONGO_DIR = Path("/content/mongodb_data")
LOCAL_OPENWEBUI_DIR = Path("/content/openwebui_data")
OPENWEBUI_VENV_DIR = Path("/content/openwebui_venv")
GATEWAY_SCRIPT = Path("/content/ollama_gateway.py")
GATEWAY_PORT = 11435
GATEWAY_API = f"http://127.0.0.1:{GATEWAY_PORT}"
OPENWEBUI_PORT = 8080
LIBRECHAT_PORT = 3080
NODE_VERSION = "v22.14.0"
LIBRECHAT_CONFIG_VERSION = "1.2.1"
VALID_HEALTH_CODES = (200, 204, 301, 302, 401)
RESERVED_CF_SUBDOMAINS = {"api", "www", "argotunnel", "update", "dash", "developers"}
RESERVED_LHR_SUBDOMAINS = {"admin", "www", "docs", "status", "twitter"}
MONGO_URLS = {
    "24": [
        "https://fastdl.mongodb.org/linux/mongodb-linux-x86_64-ubuntu2404-8.0.4.tgz",
        "https://fastdl.mongodb.org/linux/mongodb-linux-x86_64-ubuntu2204-7.0.14.tgz"
    ],
    "22": ["https://fastdl.mongodb.org/linux/mongodb-linux-x86_64-ubuntu2204-7.0.14.tgz"]
}
TOTAL_STEPS = 4

_SYNC_LOCK = getattr(sys, "_bamboy_sync_lock", None) or threading.Lock()
sys._bamboy_sync_lock = _SYNC_LOCK
_EXPORT_INDEX = getattr(sys, "_bamboy_export_index", None) or {}
sys._bamboy_export_index = _EXPORT_INDEX


class RuntimeSetupError(Exception):
    """Structured operational error with actionable troubleshooting guidance."""
    def __init__(self, title, detail, actions=None):
        super().__init__(f"{title}: {detail}")
        self.title = title
        self.detail = detail
        self.actions = actions or []


# ----------------------------------------------------------------------------
# Presentation utilities (icon-free)
# ----------------------------------------------------------------------------
def log_step(index, title):
    print(f"\n[{index}/{TOTAL_STEPS}] {title}", flush=True)
    print("-" * 78, flush=True)


def log(level, message):
    print(f"  {('[' + level + ']'):<8}{message}", flush=True)


def render_report(title, subtitle, sections, notes=None, code_blocks=None):
    """Renders a structured plain-text summary matching the native Colab theme."""
    print("\n" + "=" * 78, flush=True)
    print(APP_NAME.upper(), flush=True)
    print(f"{title}  |  {subtitle}", flush=True)
    print("=" * 78, flush=True)
    for heading, items in sections:
        print(f"\n[{heading.upper()}]", flush=True)
        for key, value in items:
            if isinstance(value, tuple):
                display_val = f"[{value[0]}]"
            elif isinstance(value, dict):
                text = str(value.get("text", ""))
                badge = value.get("badge")
                display_val = f"[{badge[0]}] {text}" if badge else text
            else:
                display_val = str(value)
            print(f"  {key:<32}: {display_val}", flush=True)
    if notes:
        print("\n[NOTES]", flush=True)
        for note in notes:
            print(f"  - {note}", flush=True)
    for label, snippet in (code_blocks or []):
        print(f"\n--- {label} ---", flush=True)
        print(snippet, flush=True)
    print("\n" + "=" * 78, flush=True)


def write_json_atomic(path, payload):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    tmp.replace(path)


def parse_service_selection(selection=None):
    """Normalizes SELECT_SERVICE into a structured launch plan (backward-compatible with legacy names)."""
    raw = str(selection if selection is not None else SELECT_SERVICE).strip()
    low = raw.lower()
    if "dual" in low:
        if "librechat" in low:
            return {
                "code": "DUAL_LIBRECHAT",
                "expose_api": True,
                "webui": "librechat",
                "dual": True,
                "title": "Dual Mode (API Tunnel + LibreChat)"
            }
        return {
            "code": "DUAL_OPENWEBUI",
            "expose_api": True,
            "webui": "openwebui",
            "dual": True,
            "title": "Dual Mode (API Tunnel + Open WebUI)"
        }
    if "open webui" in low or "openwebui" in low:
        return {
            "code": "OPENWEBUI",
            "expose_api": False,
            "webui": "openwebui",
            "dual": False,
            "title": "Open WebUI"
        }
    if "librechat" in low:
        return {
            "code": "LIBRECHAT",
            "expose_api": False,
            "webui": "librechat",
            "dual": False,
            "title": "LibreChat Web UI"
        }
    return {
        "code": "URL_TUNNEL",
        "expose_api": True,
        "webui": None,
        "dual": False,
        "title": "URL Tunnel"
    }


def mask_api_key_display(raw_key):
    """Masks raw API keys for safe terminal output and demo screenshots (e.g. sk-2dfb...0aeb)."""
    s = str(raw_key or "").strip()
    if not s:
        return "-"
    if len(s) <= 11:
        return "***"
    return f"{s[:7]}...{s[-4:]}"


def format_api_key_for_output(raw_key, mask_output=None):
    should_mask = MASK_API_KEY_IN_OUTPUT if mask_output is None else bool(mask_output)
    return mask_api_key_display(raw_key) if should_mask else str(raw_key or "")


def resolve_dual_tunnel_methods(tunnel_method=None):
    """
    Returns (webui_tunnel_method, api_tunnel_method) for Dual Mode.
    Single-domain providers (Cloudflare Named Tunnel, Ngrok) bind to the primary Web UI
    while opening a free TryCloudflare (with localhost.run fallback) companion tunnel for the API.
    """
    method = str(tunnel_method if tunnel_method is not None else TUNNEL_METHOD).strip()
    if method.startswith("localhost.run"):
        return method, method
    if method.startswith("TryCloudflare"):
        return method, method
    return method, "TryCloudflare (Free, No Token)"


# ----------------------------------------------------------------------------
# General utilities
# ----------------------------------------------------------------------------
def load_workspace_state():
    if STATE_FILE.exists():
        try:
            data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("drive_workspace"):
                return data
        except Exception:
            pass
    base = Path(os.environ.get("WORKSPACE_DIR", "/content/drive/MyDrive/AI_LLM_Workspace"))
    return {
        "drive_workspace": str(base),
        "ollama_env": {"OLLAMA_HOST": "127.0.0.1:11434", "OLLAMA_ORIGINS": "*"},
        "active_model": os.environ.get("ACTIVE_OLLAMA_MODEL", ""),
        "installed_models": []
    }


def ensure_drive_mounted(base_dir):
    if str(base_dir).startswith("/content/drive") and not os.path.ismount("/content/drive"):
        try:
            from google.colab import drive
            drive.mount("/content/drive")
        except Exception as e:
            raise RuntimeSetupError(
                "Google Drive Mount Failed",
                str(e),
                ["Authorize Google Drive access and re-run Cell 2."]
            )


def ensure_system_tools(*binaries):
    missing = [b for b in binaries if shutil.which(b) is None]
    if missing:
        subprocess.run(f"apt-get update -qq && apt-get install -y -qq {' '.join(missing)} > /dev/null",
                       shell=True, check=True)


def ensure_pip_packages(packages):
    missing = [pkg for mod, pkg in packages if importlib.util.find_spec(mod) is None]
    if missing:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", *missing], check=True)


def read_secret_or_input(direct_value, secret_name):
    value = (direct_value or "").strip()
    if value:
        return value
    if os.environ.get(secret_name):
        return os.environ[secret_name].strip()
    try:
        from google.colab import userdata
        secret_val = userdata.get(secret_name)
        return secret_val.strip() if secret_val else None
    except Exception:
        return None


def normalize_custom_url(raw_domain):
    val = (raw_domain or "").strip().rstrip("/")
    if not val:
        return ""
    if not val.startswith(("http://", "https://")):
        val = "https://" + val
    return val


def normalize_ngrok_domain(raw_domain):
    val = (raw_domain or "").strip()
    if not val:
        return ""
    if "://" in val:
        return urllib.parse.urlsplit(val).netloc.strip()
    return val.split("/", 1)[0].strip()


def extract_trycloudflare_url(log_text):
    for match in re.finditer(r"https://([a-zA-Z0-9-]+)\.trycloudflare\.com", log_text or ""):
        if match.group(1).lower() not in RESERVED_CF_SUBDOMAINS:
            return match.group(0)
    return None


def extract_localhost_run_url(log_text):
    for line in (log_text or "").splitlines():
        s = line.strip()
        if s.startswith("{") and s.endswith("}"):
            try:
                obj = json.loads(s)
            except Exception:
                obj = None
            if isinstance(obj, dict) and obj.get("address") and str(obj.get("status", "success")).lower() not in ("fail", "failed", "error"):
                addr = str(obj["address"]).strip().rstrip("/")
                if addr.startswith("http://"):
                    addr = "https://" + addr[7:]
                elif not addr.startswith("https://"):
                    addr = "https://" + addr
                host = (urllib.parse.urlsplit(addr).hostname or "").lower()
                sub = host.split(".", 1)[0] if "." in host else ""
                if (
                    host
                    and host not in ("localhost", "127.0.0.1", "localhost.run")
                    and re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,}", host)
                    and sub not in RESERVED_LHR_SUBDOMAINS
                ):
                    return addr
    for match in re.finditer(r"https://([a-zA-Z0-9-]+)\.(lhr\.life|lhr\.rocks|localhost\.run)", log_text or ""):
        if match.group(1).lower() not in RESERVED_LHR_SUBDOMAINS:
            return match.group(0)
    return None


def port_listening(port):
    try:
        with socket.create_connection(("127.0.0.1", int(port)), timeout=0.3):
            return True
    except OSError:
        return False


def process_pattern_running(pattern):
    return subprocess.run(["pgrep", "-f", pattern], stdout=subprocess.DEVNULL).returncode == 0


def get_memory_snapshot():
    ram, vram = "N/A", "N/A"
    try:
        info = {}
        for line in Path("/proc/meminfo").read_text().splitlines():
            parts = line.split()
            if len(parts) >= 2:
                info[parts[0].rstrip(":")] = int(parts[1])
        total = info.get("MemTotal", 0) / 1048576
        ram = f"{total - info.get('MemAvailable', 0) / 1048576:.1f} / {total:.1f} GB"
    except Exception:
        pass
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"], text=True
        ).strip().splitlines()[0].split(",")
        vram = f"{float(out[0]) / 1024:.1f} / {float(out[1]) / 1024:.1f} GB"
    except Exception:
        pass
    return ram, vram


def pid_alive(pid):
    try:
        pid_int = int(pid)
        os.kill(pid_int, 0)
        stat_path = Path(f"/proc/{pid_int}/stat")
        if stat_path.exists():
            stat_text = stat_path.read_text(encoding="utf-8", errors="ignore")
            rparen = stat_text.rfind(")")
            if rparen != -1:
                state = stat_text[rparen + 2:rparen + 3]
                if state in ("Z", "X"):
                    return False
        return True
    except Exception:
        return False


def proc_alive(proc, pid):
    if proc is not None:
        return proc.poll() is None
    return pid_alive(pid)


def kill_process_tree(pid, sig=signal.SIGTERM):
    try:
        os.killpg(os.getpgid(int(pid)), sig)
    except Exception:
        try:
            os.kill(int(pid), sig)
        except Exception:
            pass


def tail_file(path, lines=25):
    try:
        content = Path(path).read_text(encoding="utf-8", errors="ignore").splitlines()
        return "\n".join(content[-lines:])
    except Exception:
        return "(log unavailable)"


def run_logged(cmd, log_path, cwd=None, env=None, label="Command"):
    """Executes heavy commands while redirecting verbose output to a log file."""
    with open(log_path, "a") as lf:
        lf.write(f"\n===== {datetime.now().isoformat()} | {label} =====\n")
        lf.flush()
        res = subprocess.run(cmd, cwd=cwd, env=env, shell=isinstance(cmd, str), stdout=lf, stderr=subprocess.STDOUT)
    if res.returncode != 0:
        print(tail_file(log_path, 30))
        raise RuntimeSetupError(
            f"{label} Failed",
            f"Process exited with code {res.returncode}.",
            [f"Inspect full log at {log_path}.", "Re-run Cell 2 or enable UPGRADE_LIBRECHAT if the cache is corrupted."]
        )


def wait_for_local_port(port, timeout=60, path="/", proc=None):
    url = f"http://127.0.0.1:{port}{path}"
    deadline = time.time() + timeout
    while time.time() < deadline:
        if proc is not None and proc.poll() is not None:
            return False
        try:
            with urllib.request.urlopen(url, timeout=3) as resp:
                if resp.status < 500:
                    return True
        except urllib.error.HTTPError as e:
            if e.code < 500:
                return True
        except Exception:
            pass
        time.sleep(1)
    return False


def verify_public_url(url, path="/", attempts=10, delay=2):
    target = f"{url.rstrip('/')}{path}"
    headers = {"User-Agent": APP_NAME, "ngrok-skip-browser-warning": "true"}
    for idx in range(attempts):
        try:
            req = urllib.request.Request(target, headers=headers)
            with urllib.request.urlopen(req, timeout=8) as resp:
                if resp.status in VALID_HEALTH_CODES:
                    return True
        except urllib.error.HTTPError as e:
            if e.code in VALID_HEALTH_CODES:
                return True
        except Exception:
            pass
        if idx + 1 < attempts:
            time.sleep(delay)
    return False


def ollama_models():
    try:
        with urllib.request.urlopen(f"{OLLAMA_API}/api/tags", timeout=5) as resp:
            return [m["name"] for m in json.loads(resp.read().decode("utf-8")).get("models", [])]
    except Exception:
        return []


def ollama_alive():
    try:
        with urllib.request.urlopen(OLLAMA_API, timeout=3) as resp:
            return resp.status == 200
    except Exception:
        return False


def format_env_line(key, value):
    clean = str(value).replace("\r", " ").replace("\n", " ")
    if any(c in clean for c in (" ", "#", '"', "'")):
        return f"{key}={json.dumps(clean)}"
    return f"{key}={clean}"


# ----------------------------------------------------------------------------
# LibreChat synchronization (Markdown/JSON export & 2-generation MongoDB backup)
# ----------------------------------------------------------------------------
def _message_text(msg):
    text = msg.get("text") or ""
    if str(text).strip():
        return str(text)
    parts = []
    for item in msg.get("content") or []:
        if isinstance(item, dict) and item.get("type") == "text":
            value = item.get("text")
            if isinstance(value, dict):
                value = value.get("value", "")
            if value:
                parts.append(str(value))
    return "\n\n".join(parts)


def export_conversations(db, md_dir, json_dir):
    exported = 0
    for conv in db["conversations"].find({}, {"conversationId": 1, "title": 1, "model": 1, "updatedAt": 1}):
        conv_id = conv.get("conversationId")
        if not conv_id:
            continue
        stamp = str(conv.get("updatedAt", ""))
        if _EXPORT_INDEX.get(conv_id) == stamp:
            continue
        msgs = list(db["messages"].find({"conversationId": conv_id}).sort("createdAt", 1))
        if not msgs:
            continue
        title = conv.get("title") or "Untitled Chat"
        model = conv.get("model") or "Ollama"
        slug = f"{re.sub(r'[^A-Za-z0-9_-]+', '_', title).strip('_')[:60] or 'chat'}_{conv_id[:8]}"
        for folder, ext in ((md_dir, "md"), (json_dir, "json")):
            for old in folder.glob(f"*_{conv_id[:8]}.{ext}"):
                if old.stem != slug:
                    old.unlink(missing_ok=True)

        payload = {
            "conversationId": conv_id, "title": title, "model": model, "updatedAt": stamp,
            "messages": [{
                "sender": m.get("sender") or ("User" if m.get("isCreatedByUser") else model),
                "isCreatedByUser": bool(m.get("isCreatedByUser")),
                "text": _message_text(m),
                "createdAt": str(m.get("createdAt", ""))
            } for m in msgs]
        }
        (json_dir / f"{slug}.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

        md = [f"# {title}", "", f"- Model: `{model}`", f"- Conversation ID: `{conv_id}`",
              f"- Last updated: `{stamp}`", "", "---", ""]
        for m in payload["messages"]:
            role = "User" if m["isCreatedByUser"] else m["sender"]
            md.append(f"### {role}\n\n{m['text']}\n\n---\n")
        (md_dir / f"{slug}.md").write_text("\n".join(md), encoding="utf-8")
        _EXPORT_INDEX[conv_id] = stamp
        exported += 1
    return exported


def verify_zst_archive(archive_path):
    if not archive_path.exists() or archive_path.stat().st_size == 0:
        return False
    res = subprocess.run(["tar", "-I", "zstd", "-tf", str(archive_path)],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return res.returncode == 0


def backup_mongodb(client, lc_drive_dir, logs_dir):
    """Consistent 2-generation backup: fsyncLock -> local archive -> unlock -> rotate prev -> atomic copy."""
    if not LOCAL_MONGO_DIR.exists() or not any(LOCAL_MONGO_DIR.iterdir()):
        return False
    archive = lc_drive_dir / "mongodb_backup.tar.zst"
    prev_archive = lc_drive_dir / "mongodb_backup.prev.tar.zst"
    local_tmp = Path("/content/mongodb_backup.tmp.tar.zst")
    drive_tmp = lc_drive_dir / "mongodb_backup.tmp.tar.zst"
    locked, ok = False, False
    try:
        client.admin.command("fsync", lock=True)
        locked = True
        res = subprocess.run(
            ["tar", "-I", "zstd -1 -T0", "--exclude=./diagnostic.data", "--exclude=./mongod.lock",
             "-cf", str(local_tmp), "-C", str(LOCAL_MONGO_DIR), "."],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        ok = res.returncode == 0 and local_tmp.exists() and local_tmp.stat().st_size > 0
    except Exception:
        ok = False
    finally:
        if locked:
            try:
                client.admin.command("fsyncUnlock")
            except Exception:
                pass
    if ok:
        if archive.exists() and archive.stat().st_size > 0:
            try:
                prev_tmp = lc_drive_dir / "mongodb_backup.prev.tmp.tar.zst"
                shutil.copyfile(archive, prev_tmp)
                prev_tmp.replace(prev_archive)
            except Exception:
                pass
        try:
            shutil.copyfile(local_tmp, drive_tmp)
            drive_tmp.replace(archive)
        except Exception:
            drive_tmp.unlink(missing_ok=True)
            ok = False
        if ok:
            try:
                (logs_dir / "librechat_backup_status.json").write_text(json.dumps({
                    "updated_at": datetime.now().isoformat(),
                    "primary_archive": str(archive),
                    "primary_size_bytes": archive.stat().st_size,
                    "previous_archive": str(prev_archive) if prev_archive.exists() else None,
                    "generations": 2 if prev_archive.exists() else 1
                }, indent=2), encoding="utf-8")
            except Exception:
                pass
    local_tmp.unlink(missing_ok=True)
    return ok


def sync_librechat_once(base_dir, export_md=True):
    with _SYNC_LOCK:
        lc_drive_dir = base_dir / "librechat_data"
        logs_dir = base_dir / "logs"
        md_dir = base_dir / "outputs" / "librechat_markdown"
        json_dir = base_dir / "chat_history" / "librechat_json"
        for d in (lc_drive_dir, logs_dir, md_dir, json_dir):
            d.mkdir(parents=True, exist_ok=True)
        client = None
        try:
            from pymongo import MongoClient
            client = MongoClient("mongodb://127.0.0.1:27017/", serverSelectionTimeoutMS=3000)
            client.admin.command("ping")
            if export_md:
                try:
                    export_conversations(client["LibreChat"], md_dir, json_dir)
                except Exception:
                    pass
            return backup_mongodb(client, lc_drive_dir, logs_dir)
        except Exception:
            return False
        finally:
            if client is not None:
                client.close()


def sync_openwebui_once(base_dir):
    """Consistent 2-generation Open WebUI backup (SQLite online backup API -> NVMe tar.zst -> atomic Drive copy)."""
    with _SYNC_LOCK:
        if not LOCAL_OPENWEBUI_DIR.exists() or not any(LOCAL_OPENWEBUI_DIR.iterdir()):
            return False
        ow_drive_dir = base_dir / "openwebui_data"
        logs_dir = base_dir / "logs"
        for d in (ow_drive_dir, logs_dir):
            d.mkdir(parents=True, exist_ok=True)

        archive = ow_drive_dir / "openwebui_backup.tar.zst"
        prev_archive = ow_drive_dir / "openwebui_backup.prev.tar.zst"
        stage_dir = Path("/content/openwebui_backup_stage")
        local_tmp = Path("/content/openwebui_backup.tmp.tar.zst")
        drive_tmp = ow_drive_dir / "openwebui_backup.tmp.tar.zst"
        ok = False
        try:
            shutil.rmtree(stage_dir, ignore_errors=True)
            stage_dir.mkdir(parents=True, exist_ok=True)
            for item in LOCAL_OPENWEBUI_DIR.iterdir():
                if item.name in ("webui.db", "webui.db-wal", "webui.db-shm", "cache"):
                    continue
                dest = stage_dir / item.name
                if item.is_dir():
                    shutil.copytree(item, dest, dirs_exist_ok=True)
                elif item.is_file():
                    shutil.copy2(item, dest)
            db_src = LOCAL_OPENWEBUI_DIR / "webui.db"
            if db_src.exists():
                src_conn = sqlite3.connect(str(db_src), timeout=10)
                dst_conn = sqlite3.connect(str(stage_dir / "webui.db"))
                try:
                    src_conn.backup(dst_conn)
                finally:
                    dst_conn.close()
                    src_conn.close()
            res = subprocess.run(
                ["tar", "-I", "zstd -1 -T0", "-cf", str(local_tmp), "-C", str(stage_dir), "."],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
            ok = res.returncode == 0 and local_tmp.exists() and local_tmp.stat().st_size > 0
        except Exception:
            ok = False
        finally:
            shutil.rmtree(stage_dir, ignore_errors=True)

        if ok:
            if archive.exists() and archive.stat().st_size > 0:
                try:
                    prev_tmp = ow_drive_dir / "openwebui_backup.prev.tmp.tar.zst"
                    shutil.copyfile(archive, prev_tmp)
                    prev_tmp.replace(prev_archive)
                except Exception:
                    pass
            try:
                shutil.copyfile(local_tmp, drive_tmp)
                drive_tmp.replace(archive)
            except Exception:
                drive_tmp.unlink(missing_ok=True)
                ok = False
            if ok:
                try:
                    (logs_dir / "openwebui_backup_status.json").write_text(json.dumps({
                        "updated_at": datetime.now().isoformat(),
                        "primary_archive": str(archive),
                        "primary_size_bytes": archive.stat().st_size,
                        "previous_archive": str(prev_archive) if prev_archive.exists() else None,
                        "generations": 2 if prev_archive.exists() else 1
                    }, indent=2), encoding="utf-8")
                except Exception:
                    pass
        local_tmp.unlink(missing_ok=True)
        return ok


# ----------------------------------------------------------------------------
# Service lifecycle & Tunnel Watchdog
# ----------------------------------------------------------------------------
def mongod_running():
    return subprocess.run(["pgrep", "-f", "mongod --dbpath"], stdout=subprocess.DEVNULL).returncode == 0


def stop_all_previous_services(state):
    log_step(1, "Stopping Previous Services & Tunnels")
    base_dir = Path(state["drive_workspace"])

    for attr in ("_librechat_sync_stop_event", "_openwebui_sync_stop_event", "_bamboy_tunnel_watchdog_stop"):
        evt = getattr(sys, attr, None)
        if evt is not None:
            evt.set()
            setattr(sys, attr, None)

    pid_info = {}
    if SERVICE_PID_FILE.exists():
        try:
            pid_info = json.loads(SERVICE_PID_FILE.read_text(encoding="utf-8"))
        except Exception:
            pid_info = {}
    prev_service = pid_info.get("service", "")
    if prev_service in ("LIBRECHAT", "DUAL_LIBRECHAT") and mongod_running():
        log("INFO", "Saving final LibreChat database backup to Google Drive ...")
        if sync_librechat_once(base_dir, export_md=AUTO_EXPORT_LIBRECHAT_MD):
            log("OK", "2-generation LibreChat database backup saved.")
    if prev_service in ("OPENWEBUI", "DUAL_OPENWEBUI") and LOCAL_OPENWEBUI_DIR.exists():
        log("INFO", "Saving final Open WebUI SQLite backup to Google Drive ...")
        if sync_openwebui_once(base_dir):
            log("OK", "2-generation Open WebUI backup saved.")
    for pid in pid_info.get("pids", []):
        kill_process_tree(pid)
    SERVICE_PID_FILE.unlink(missing_ok=True)
    (base_dir / "logs" / "active_service.json").unlink(missing_ok=True)

    try:
        from pyngrok import ngrok
        ngrok.kill()
    except Exception:
        pass

    if mongod_running() and shutil.which("mongod"):
        subprocess.run(["mongod", "--dbpath", str(LOCAL_MONGO_DIR), "--shutdown"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    stop_patterns = (
        "cloudflared tunnel", "nokey@localhost.run", "ngrok",
        "api/server/index.js", "open-webui serve", "open_webui",
        "ollama_gateway.py", "mongod --dbpath"
    )
    for pattern in stop_patterns:
        subprocess.run(["pkill", "-TERM", "-f", pattern], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    for _ in range(16):
        busy = (
            mongod_running()
            or port_listening(GATEWAY_PORT)
            or port_listening(OPENWEBUI_PORT)
            or port_listening(LIBRECHAT_PORT)
            or process_pattern_running("ollama_gateway.py")
            or process_pattern_running("open-webui serve")
            or process_pattern_running("cloudflared tunnel")
            or process_pattern_running("nokey@localhost.run")
        )
        if not busy:
            break
        time.sleep(0.5)

    still_busy = False
    for pattern in stop_patterns:
        if process_pattern_running(pattern):
            subprocess.run(["pkill", "-KILL", "-f", pattern], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            still_busy = True
    if still_busy:
        time.sleep(1)

    if UNLOAD_VRAM_ON_SWITCH:
        try:
            with urllib.request.urlopen(f"{OLLAMA_API}/api/ps", timeout=3) as resp:
                running = json.loads(resp.read().decode("utf-8")).get("models", [])
            for m in running:
                req = urllib.request.Request(
                    f"{OLLAMA_API}/api/generate",
                    data=json.dumps({"model": m["name"], "keep_alive": 0}).encode("utf-8"),
                    headers={"Content-Type": "application/json"}, method="POST"
                )
                urllib.request.urlopen(req, timeout=10).read()
            if running:
                log("OK", f"Unloaded {len(running)} model(s) from VRAM.")
        except Exception:
            pass

    gc.collect()
    ram, vram = get_memory_snapshot()
    log("OK", f"Previous services stopped | RAM {ram} | VRAM {vram}")


def ensure_ollama_ready(state):
    log_step(2, "Verifying Ollama Server & Installed Models")
    logs_dir = Path(state["drive_workspace"]) / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    if not ollama_alive():
        if shutil.which("ollama") is None:
            raise RuntimeSetupError(
                "Ollama Not Installed",
                "The ollama binary was not found in this runtime.",
                ["Run Cell 1 first to install and start the Ollama server."]
            )
        log("WARN", "Ollama server is offline; restarting with Cell 1 configuration ...")
        env = os.environ.copy()
        for key in ("OLLAMA_CONTEXT_LENGTH", "OLLAMA_MODELS"):
            env.pop(key, None)
        env.update({k: str(v) for k, v in state.get("ollama_env", {}).items()})
        LOCAL_LOG_DIR.mkdir(parents=True, exist_ok=True)
        with open(LOCAL_LOG_DIR / "ollama_server.log", "a") as lf:
            proc = subprocess.Popen(["ollama", "serve"], stdout=lf, stderr=subprocess.STDOUT,
                                    env=env, start_new_session=True)
        for _ in range(30):
            if proc.poll() is not None:
                break
            if ollama_alive():
                break
            time.sleep(1)
    if not ollama_alive():
        raise RuntimeSetupError(
            "Ollama Server Unreachable",
            f"Could not connect to Ollama at {OLLAMA_API}.",
            ["Re-run Cell 1 to restart the Ollama server."]
        )
    models = ollama_models()
    log("OK", f"Ollama online at {OLLAMA_API} | Installed models: {len(models)}")
    if not models:
        log("WARN", "No models installed yet. Download a model in Cell 1.")
    return models


def ensure_cloudflared():
    if shutil.which("cloudflared") is not None:
        return
    log("INFO", "Downloading cloudflared binary ...")
    tmp_bin = Path("/usr/local/bin/cloudflared.tmp")
    dst_bin = Path("/usr/local/bin/cloudflared")
    try:
        subprocess.run(
            ["curl", "-fsSL", "--retry", "3", "-o", str(tmp_bin),
             "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64"],
            check=True
        )
        os.chmod(tmp_bin, 0o755)
        ver = subprocess.run([str(tmp_bin), "--version"], capture_output=True, text=True)
        if ver.returncode != 0:
            raise RuntimeError(ver.stderr.strip() or "invalid binary")
        os.replace(tmp_bin, dst_bin)
    except Exception as e:
        tmp_bin.unlink(missing_ok=True)
        raise RuntimeSetupError(
            "cloudflared Installation Failed",
            str(e),
            ["Verify Colab internet connectivity and re-run Cell 2."]
        )


def _mirror_log(src, dst):
    try:
        if src.exists():
            shutil.copyfile(src, dst)
    except Exception:
        pass


def ensure_ssh_client():
    if shutil.which("ssh") is not None:
        return
    log("INFO", "Installing openssh-client ...")
    subprocess.run("apt-get update -qq && apt-get install -y -qq openssh-client > /dev/null", shell=True, check=True)


def start_localhost_run(port, logs_dir, check_path="/"):
    ensure_ssh_client()
    LOCAL_LOG_DIR.mkdir(parents=True, exist_ok=True)
    lhr_log = LOCAL_LOG_DIR / f"localhost_run_port_{port}.log"
    lhr_log.unlink(missing_ok=True)
    cmd = [
        "ssh", "-n", "-T",
        "-o", "BatchMode=yes",
        "-o", "StrictHostKeyChecking=no",
        "-o", "UserKnownHostsFile=/dev/null",
        "-o", "ConnectTimeout=15",
        "-o", "ServerAliveInterval=30",
        "-o", "ServerAliveCountMax=3",
        "-o", "ExitOnForwardFailure=yes",
        "-R", f"80:127.0.0.1:{port}",
        "nokey@localhost.run",
        "--", "--output", "json"
    ]
    with open(lhr_log, "w") as out:
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, start_new_session=True)

    lhr_url = None
    for _ in range(30):
        text = lhr_log.read_text(encoding="utf-8", errors="ignore") if lhr_log.exists() else ""
        lhr_url = extract_localhost_run_url(text)
        if lhr_url:
            break
        if proc.poll() is not None:
            break
        time.sleep(1)

    _mirror_log(lhr_log, logs_dir / lhr_log.name)
    if not lhr_url:
        kill_process_tree(proc.pid)
        try:
            proc.wait(timeout=5)
        except Exception:
            pass
        print(tail_file(lhr_log, 12))
        return None, None, None

    ok = verify_public_url(lhr_url, check_path)
    return {"url": lhr_url, "verified": ok, "mode": "localhost_run"}, proc.pid, proc


def start_trycloudflare(port, logs_dir, rewrite_host_header=False, check_path="/", max_attempts=2):
    ensure_cloudflared()
    LOCAL_LOG_DIR.mkdir(parents=True, exist_ok=True)
    cf_log = LOCAL_LOG_DIR / f"cloudflared_port_{port}.log"
    cmd = ["cloudflared", "tunnel", "--protocol", "http2", "--url", f"http://127.0.0.1:{port}", "--no-autoupdate"]
    if rewrite_host_header:
        cmd += ["--http-host-header", f"localhost:{port}"]

    last_err = "failed"
    for attempt in range(1, max_attempts + 1):
        cf_log.unlink(missing_ok=True)
        with open(cf_log, "w") as out:
            proc = subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT, start_new_session=True)

        cf_url, registered, text = None, False, ""
        for _ in range(35):
            text = cf_log.read_text(encoding="utf-8", errors="ignore") if cf_log.exists() else ""
            if not cf_url:
                cf_url = extract_trycloudflare_url(text)
            if "Registered tunnel connection" in text:
                registered = True
            if cf_url and registered:
                break
            if proc.poll() is not None:
                break
            time.sleep(1)

        _mirror_log(cf_log, logs_dir / cf_log.name)
        if cf_url:
            ok = verify_public_url(cf_url, check_path)
            return {"url": cf_url, "verified": ok, "mode": "trycloudflare"}, proc.pid, proc, None

        kill_process_tree(proc.pid)
        try:
            proc.wait(timeout=5)
        except Exception:
            pass
        is_429 = ("status 429" in text) or ("Tunnelstore request failed" in text)
        last_err = "rate_limited_429" if is_429 else "failed"
        if is_429 and attempt < max_attempts:
            log("WARN", f"TryCloudflare rate-limited (HTTP 429). Retrying in 5s ({attempt + 1}/{max_attempts}) ...")
            time.sleep(5)
            continue
        print(tail_file(cf_log, 12))
        break

    return None, None, None, last_err


def start_named_cloudflare(port, logs_dir, check_path="/"):
    token = read_secret_or_input(CF_TUNNEL_TOKEN, "CF_TUNNEL_TOKEN")
    if not token:
        raise RuntimeSetupError(
            "Missing CF_TUNNEL_TOKEN",
            "Cloudflare Named Tunnel requires a tunnel token from Cloudflare Zero Trust.",
            ["Create a tunnel under Cloudflare Zero Trust -> Networks -> Tunnels.",
             "Point the Public Hostname origin to http://127.0.0.1:" + str(port) + ".",
             "Store the token in Colab Secrets as CF_TUNNEL_TOKEN or enter it in Cell 2."]
        )
    ensure_cloudflared()
    LOCAL_LOG_DIR.mkdir(parents=True, exist_ok=True)
    cf_log = LOCAL_LOG_DIR / f"cloudflared_named_{port}.log"
    cf_log.unlink(missing_ok=True)
    env = os.environ.copy()
    env["TUNNEL_TOKEN"] = token
    with open(cf_log, "w") as out:
        proc = subprocess.Popen(
            ["cloudflared", "tunnel", "--protocol", "http2", "--no-autoupdate", "run"],
            stdout=out, stderr=subprocess.STDOUT, env=env, start_new_session=True
        )
    connected = False
    for _ in range(30):
        text = cf_log.read_text(encoding="utf-8", errors="ignore") if cf_log.exists() else ""
        if "Registered tunnel connection" in text:
            connected = True
            break
        if proc.poll() is not None:
            break
        time.sleep(1)

    _mirror_log(cf_log, logs_dir / cf_log.name)
    if not connected:
        rc = proc.poll()
        kill_process_tree(proc.pid)
        try:
            proc.wait(timeout=5)
        except Exception:
            pass
        print(tail_file(cf_log, 15))
        detail = f"cloudflared exited with code {rc}." if rc is not None else "No tunnel connection registered within 30 seconds."
        raise RuntimeSetupError(
            "Cloudflare Named Tunnel Failed",
            detail,
            ["Verify your CF_TUNNEL_TOKEN in Cloudflare Zero Trust.", f"Check full log at {cf_log}."]
        )
    custom_url = normalize_custom_url(CF_CUSTOM_DOMAIN)
    verified = verify_public_url(custom_url, check_path) if custom_url else True
    display_url = custom_url or f"(configured Cloudflare Public Hostname -> http://127.0.0.1:{port})"
    return {"url": display_url, "verified": verified, "mode": "named_cloudflare", "has_url": bool(custom_url)}, proc.pid, proc


def start_tunnels_for_port(port, logs_dir, rewrite_host_header=False, check_path="/", method_override=None, label_prefix="", role=""):
    endpoints, pids, handles = {}, [], {}
    method = str(method_override if method_override is not None else TUNNEL_METHOD).strip()
    use_named_cf = method.startswith("Cloudflare Named")
    use_try_cf = method.startswith(("TryCloudflare", "Both"))
    use_lhr = method.startswith("localhost.run")
    use_ngrok = method.startswith(("Ngrok", "Both"))
    cf_err = None

    def _ep_name(provider):
        return f"{label_prefix} ({provider})" if label_prefix else provider

    def _enrich(info):
        enriched = dict(info)
        enriched["port"] = int(port)
        enriched["check_path"] = check_path
        if role:
            enriched["role"] = role
        return enriched

    if use_named_cf:
        info, pid, proc = start_named_cloudflare(port, logs_dir, check_path)
        ep_key = _ep_name("Cloudflare")
        endpoints[ep_key] = _enrich(info)
        pids.append(pid)
        handles[ep_key] = {
            "pid": pid, "proc": proc, "mode": "named_cloudflare", "port": port, "role": role,
            "rewrite": rewrite_host_header, "check_path": check_path, "http_check": bool(info.get("has_url") and info["verified"])
        }
        log("OK", f"{ep_key}: {info['url']} ({'verified' if info['verified'] else 'connected'})")

    if use_try_cf:
        info, pid, proc, cf_err = start_trycloudflare(port, logs_dir, rewrite_host_header, check_path)
        if info:
            ep_key = _ep_name("TryCloudflare")
            endpoints[ep_key] = _enrich(info)
            pids.append(pid)
            handles[ep_key] = {
                "pid": pid, "proc": proc, "mode": "trycloudflare", "port": port, "role": role,
                "rewrite": rewrite_host_header, "check_path": check_path, "http_check": True
            }
            log("OK", f"{ep_key}: {info['url']} ({'verified' if info['verified'] else 'DNS propagating'})")
        else:
            if cf_err == "rate_limited_429":
                log("WARN", "TryCloudflare rate-limited (HTTP 429) on shared Colab IP. Falling back automatically to localhost.run ...")
            else:
                log("WARN", f"TryCloudflare failed ({LOCAL_LOG_DIR / f'cloudflared_port_{port}.log'}). Falling back automatically to localhost.run ...")
            use_lhr = True

    if use_lhr:
        info, pid, proc = start_localhost_run(port, logs_dir, check_path)
        if info:
            ep_key = _ep_name("localhost.run")
            endpoints[ep_key] = _enrich(info)
            pids.append(pid)
            handles[ep_key] = {
                "pid": pid, "proc": proc, "mode": "localhost_run", "port": port, "role": role,
                "rewrite": rewrite_host_header, "check_path": check_path, "http_check": True
            }
            log("OK", f"{ep_key}: {info['url']} ({'verified' if info['verified'] else 'active'})")
        else:
            log("FAIL", f"localhost.run failed to produce a URL. Log: {LOCAL_LOG_DIR / f'localhost_run_port_{port}.log'}")

    if use_ngrok:
        token = read_secret_or_input(NGROK_AUTH_TOKEN, "NGROK_AUTH_TOKEN")
        if not token:
            log("WARN", "Ngrok skipped: NGROK_AUTH_TOKEN is empty (form and Colab Secrets).")
        else:
            ensure_pip_packages([("pyngrok", "pyngrok")])
            from pyngrok import ngrok
            ngrok.set_auth_token(token)
            kwargs = {}
            if rewrite_host_header:
                kwargs["host_header"] = f"localhost:{port}"
            static_domain = normalize_ngrok_domain(NGROK_STATIC_DOMAIN)
            if static_domain:
                kwargs["domain"] = static_domain
            try:
                try:
                    tunnel = ngrok.connect(addr=str(port), proto="http", **kwargs)
                except Exception:
                    if "host_header" not in kwargs:
                        raise
                    kwargs.pop("host_header", None)
                    tunnel = ngrok.connect(addr=str(port), proto="http", **kwargs)
                ngrok_url = tunnel.public_url.replace("http://", "https://")
                ok = verify_public_url(ngrok_url, check_path)
                ep_key = _ep_name("Ngrok")
                endpoints[ep_key] = _enrich({"url": ngrok_url, "verified": ok, "mode": "ngrok"})
                log("OK", f"{ep_key}: {ngrok_url} ({'verified' if ok else 'active'})")
            except Exception as e:
                log("FAIL", f"Ngrok failed: {e}")

    if not endpoints:
        if cf_err == "rate_limited_429":
            detail = "TryCloudflare was rate-limited (HTTP 429) on this shared Colab IP and the localhost.run fallback could not connect."
            actions = [
                "Use 'Cloudflare Named Tunnel (Custom Domain)' (free, permanent, unaffected by TryCloudflare rate limits).",
                "Or use 'Ngrok (Auth Token Required)' with a free token from dashboard.ngrok.com.",
                "Or wait 1-2 minutes and re-run Cell 2."
            ]
        else:
            detail = "No tunnel provider succeeded."
            actions = [
                "Check Colab network connectivity or your Cloudflare/Ngrok token.",
                "Try selecting 'localhost.run (Free, SSH No Token)', 'Cloudflare Named Tunnel', or 'Ngrok', then re-run Cell 2."
            ]
        raise RuntimeSetupError("Public Tunnel Failed", detail, actions)
    return endpoints, pids, handles


def start_tunnel_watchdog(service_code, service_port, active_model, endpoints, tracked_pids, handles, logs_dir, service_meta=None):
    """Monitors active tunnel processes in the background and auto-reconnects each endpoint independently."""
    if not ENABLE_TUNNEL_WATCHDOG or not handles:
        return False
    stop_evt = threading.Event()
    sys._bamboy_tunnel_watchdog_stop = stop_evt
    wd_lock = threading.Lock()
    wd_log = logs_dir / "tunnel_watchdog.log"
    extra_meta = dict(service_meta or {})

    def _write_wd(msg):
        try:
            with open(wd_log, "a", encoding="utf-8") as f:
                f.write(f"{datetime.now().isoformat()} | {msg}\n")
        except Exception:
            pass

    def _loop():
        fail_counts = {name: 0 for name in handles}
        while not stop_evt.wait(45):
            for name, h in list(handles.items()):
                alive = proc_alive(h.get("proc"), h["pid"])
                url = endpoints.get(name, {}).get("url", "")
                do_http = alive and h.get("http_check", True) and url.startswith("https://")
                reachable = verify_public_url(url, h["check_path"], attempts=2, delay=2) if do_http else alive
                if alive and reachable:
                    fail_counts[name] = 0
                    continue
                fail_counts[name] += 1
                if alive and fail_counts[name] < 3:
                    continue
                if stop_evt.is_set():
                    return
                _write_wd(f"RECONNECT {name} (alive={alive}, fail_count={fail_counts[name]})")
                kill_process_tree(h["pid"])
                if h.get("proc") is not None:
                    try:
                        h["proc"].wait(timeout=5)
                    except Exception:
                        pass
                if stop_evt.is_set():
                    return
                try:
                    if h["mode"] == "named_cloudflare":
                        new_info, new_pid, new_proc = start_named_cloudflare(h["port"], logs_dir, h["check_path"])
                    elif h["mode"] == "localhost_run":
                        new_info, new_pid, new_proc = start_localhost_run(h["port"], logs_dir, h["check_path"])
                    else:
                        new_info, new_pid, new_proc, cf_err = start_trycloudflare(h["port"], logs_dir, h["rewrite"], h["check_path"], max_attempts=1)
                        if not new_info:
                            _write_wd(f"FALLBACK {name} ({cf_err}) -> localhost.run")
                            new_info, new_pid, new_proc = start_localhost_run(h["port"], logs_dir, h["check_path"])
                            if new_info:
                                h["mode"] = "localhost_run"
                    if stop_evt.is_set():
                        if new_pid:
                            kill_process_tree(new_pid)
                        return
                    if new_info and new_pid:
                        enriched = dict(new_info)
                        enriched["port"] = int(h["port"])
                        enriched["check_path"] = h["check_path"]
                        if h.get("role"):
                            enriched["role"] = h["role"]
                        with wd_lock:
                            old_pid = h["pid"]
                            h["pid"] = new_pid
                            h["proc"] = new_proc
                            endpoints[name] = enriched
                            if old_pid in tracked_pids:
                                tracked_pids.remove(old_pid)
                            tracked_pids.append(new_pid)
                            fail_counts[name] = 0
                            write_json_atomic(SERVICE_PID_FILE, {
                                "service": service_code, "started_at": datetime.now().isoformat(), "pids": tracked_pids
                            })
                            write_json_atomic(logs_dir / "active_service.json", {
                                "service": service_code, "updated_at": datetime.now().isoformat(),
                                "local_port": service_port, "active_model": active_model,
                                **extra_meta,
                                "watchdog": True, "endpoints": endpoints
                            })
                        _write_wd(f"RESTORED {name} -> {enriched['url']}")
                except Exception as e:
                    _write_wd(f"ERROR {name}: {e}")

    threading.Thread(target=_loop, daemon=True).start()
    log("OK", f"Tunnel Watchdog active ({len(handles)} monitored tunnel(s), 45s interval).")
    return True


# ----------------------------------------------------------------------------
# Service 1: API Gateway (Auth + Rate Limiting + Usage Metrics)
# ----------------------------------------------------------------------------
GATEWAY_CODE = r'''
import os
import hmac
import json
import time
import asyncio
import hashlib
import logging
from collections import deque
from datetime import datetime
from pathlib import Path
from logging.handlers import RotatingFileHandler
from aiohttp import web, ClientSession, ClientTimeout, TCPConnector, ClientError

UPSTREAM = os.environ.get("GATEWAY_UPSTREAM", "http://127.0.0.1:11434")
PORT = int(os.environ.get("GATEWAY_PORT", "11435"))
API_KEYS = [k.strip() for k in os.environ.get("GATEWAY_API_KEYS", "").split(",") if k.strip()]
INTERNAL_KEY = os.environ.get("GATEWAY_INTERNAL_KEY", "").strip()
INTERNAL_KEY_ID = "webui-internal"
RATE_LIMIT_RPM = max(0, int(os.environ.get("GATEWAY_RATE_LIMIT_RPM", "0")))
THINKING_MODE = os.environ.get("GATEWAY_THINKING_MODE", "Auto (Model Default)")
USAGE_FILE = Path(os.environ.get("GATEWAY_USAGE_FILE", "/content/gateway_usage.json"))
PUBLIC_PATHS = {"/", "/healthz"}
PROXY_HEADERS = ("X-Forwarded-For", "X-Forwarded-Proto", "X-Forwarded-Host", "CF-Connecting-IP", "CF-Ray", "Forwarded", "X-Real-IP")
REQ_DROP = {"host", "origin", "accept-encoding", "connection", "keep-alive", "proxy-authorization",
            "proxy-connection", "te", "trailer", "transfer-encoding", "upgrade", "content-length",
            "authorization", "x-api-key", "api-key"}
RESP_DROP = {"connection", "keep-alive", "transfer-encoding", "content-length", "upgrade", "trailer"}
CORS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "GET, POST, PUT, PATCH, DELETE, HEAD, OPTIONS",
    "Access-Control-Allow-Headers": "Authorization, Content-Type, X-API-Key, api-key, *",
    "Access-Control-Max-Age": "86400"
}

logger = logging.getLogger("gateway")
logger.setLevel(logging.INFO)
handler = RotatingFileHandler(os.environ.get("GATEWAY_ACCESS_LOG", "/content/gateway_access.log"),
                              maxBytes=5 * 1024 * 1024, backupCount=3)
handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
logger.addHandler(handler)

RATE_WINDOWS = {}
METRICS = {}
METRICS_DIRTY = False


def mask_key(raw_key):
    if not raw_key:
        return "anonymous"
    digest = hashlib.sha256(raw_key.encode()).hexdigest()[:6]
    if len(raw_key) > 10:
        return f"{raw_key[:6]}...{raw_key[-4:]}#{digest}"
    return f"key#{digest}"


def _normalize_metric_entry(entry):
    e = dict(entry) if isinstance(entry, dict) else {}
    rl = int(e.get("rate_limited_429", e.get("rate_limited", 0)) or 0)
    e["requests"] = int(e.get("requests", 0) or 0)
    e["errors"] = int(e.get("errors", 0) or 0)
    e["rate_limited"] = rl
    e["rate_limited_429"] = rl
    e["err_4xx"] = int(e.get("err_4xx", 0) or 0)
    e["err_5xx"] = int(e.get("err_5xx", 0) or 0)
    e["err_disconnect"] = int(e.get("err_disconnect", 0) or 0)
    e["prompt_tokens"] = int(e.get("prompt_tokens", 0) or 0)
    e["completion_tokens"] = int(e.get("completion_tokens", 0) or 0)
    e["total_latency_s"] = float(e.get("total_latency_s", 0.0) or 0.0)
    e["avg_latency_s"] = float(e.get("avg_latency_s", 0.0) or 0.0)
    if not isinstance(e.get("models"), dict):
        e["models"] = {}
    e["last_seen"] = str(e.get("last_seen", "") or "")
    return e


def load_existing_metrics():
    if USAGE_FILE.exists():
        try:
            data = json.loads(USAGE_FILE.read_text(encoding="utf-8"))
            if isinstance(data.get("keys"), dict):
                for k, v in data["keys"].items():
                    METRICS[k] = _normalize_metric_entry(v)
        except Exception:
            pass


def save_metrics():
    global METRICS_DIRTY
    if not METRICS_DIRTY:
        return
    try:
        USAGE_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = USAGE_FILE.with_suffix(".tmp")
        payload = {
            "updated_at": datetime.now().isoformat(),
            "rate_limit_rpm": RATE_LIMIT_RPM,
            "thinking_mode": THINKING_MODE,
            "keys": METRICS
        }
        tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        tmp.replace(USAGE_FILE)
        METRICS_DIRTY = False
    except Exception:
        pass


def record_metric(key_id, status, latency_s, model="", prompt_tokens=0, completion_tokens=0):
    global METRICS_DIRTY
    entry = _normalize_metric_entry(METRICS.get(key_id))
    METRICS[key_id] = entry
    entry["requests"] += 1
    code = int(status or 0)
    if code == 429:
        entry["rate_limited"] += 1
        entry["rate_limited_429"] += 1
    elif code == 499:
        entry["errors"] += 1
        entry["err_disconnect"] += 1
    elif 400 <= code <= 498:
        entry["errors"] += 1
        entry["err_4xx"] += 1
    elif 500 <= code <= 599:
        entry["errors"] += 1
        entry["err_5xx"] += 1
    elif code >= 400:
        entry["errors"] += 1
    entry["prompt_tokens"] += int(prompt_tokens or 0)
    entry["completion_tokens"] += int(completion_tokens or 0)
    entry["total_latency_s"] = round(entry["total_latency_s"] + float(latency_s or 0.0), 3)
    entry["avg_latency_s"] = round(entry["total_latency_s"] / max(1, entry["requests"]), 3)
    entry["last_seen"] = datetime.now().isoformat()
    if model:
        entry["models"][model] = entry["models"].get(model, 0) + 1
    METRICS_DIRTY = True


def resolve_default_think(thinking_mode):
    low = str(thinking_mode or "").strip().lower()
    if "thinking on" in low or low in ("on", "true", "enabled"):
        return True
    if "thinking off" in low or low in ("off", "false", "disabled"):
        return False
    return None


def build_thinking_candidates(path, body_bytes, thinking_mode):
    """
    Returns ordered candidate request bodies for THINKING_MODE injection:
    - /v1/chat/completions (3-stage HTTP 400 fallback):
      1) {"think": default_think, "chat_template_kwargs": {..., "enable_thinking": default_think}}
      2) {"think": default_think} ONLY (without chat_template_kwargs)
      3) original unmodified body_bytes
    - /api/chat and /api/generate (2-stage HTTP 400 fallback):
      1) {"think": default_think}
      2) original unmodified body_bytes
    Never overwrites explicit client think, reasoning_effort, or chat_template_kwargs.enable_thinking.
    """
    default_think = resolve_default_think(thinking_mode)
    if default_think is None or not body_bytes:
        return [body_bytes]
    clean_path = (path or "").split("?", 1)[0].rstrip("/")
    is_ollama_native = clean_path in ("/api/chat", "/api/generate")
    is_openai_chat = clean_path == "/v1/chat/completions"
    if not (is_ollama_native or is_openai_chat):
        return [body_bytes]
    try:
        payload = json.loads(body_bytes.decode("utf-8"))
    except Exception:
        return [body_bytes]
    if not isinstance(payload, dict):
        return [body_bytes]

    if is_ollama_native:
        if "think" in payload:
            return [body_bytes]
        p1 = dict(payload)
        p1["think"] = default_think
        return [json.dumps(p1).encode("utf-8"), body_bytes]

    existing_kwargs = payload.get("chat_template_kwargs")
    has_enable_thinking = isinstance(existing_kwargs, dict) and ("enable_thinking" in existing_kwargs)
    if ("think" in payload) or ("reasoning_effort" in payload) or has_enable_thinking:
        return [body_bytes]

    merged_kwargs = dict(existing_kwargs) if isinstance(existing_kwargs, dict) else {}
    merged_kwargs["enable_thinking"] = default_think
    p1 = dict(payload)
    p1["think"] = default_think
    p1["chat_template_kwargs"] = merged_kwargs

    p2 = {k: v for k, v in payload.items() if k != "chat_template_kwargs"}
    p2["think"] = default_think

    return [json.dumps(p1).encode("utf-8"), json.dumps(p2).encode("utf-8"), body_bytes]


def apply_thinking_default(path, body_bytes, thinking_mode):
    """Returns (primary_body_bytes, was_injected) using build_thinking_candidates()."""
    candidates = build_thinking_candidates(path, body_bytes, thinking_mode)
    return candidates[0], (len(candidates) > 1)


def check_rate_limit(key_id):
    if key_id == INTERNAL_KEY_ID or RATE_LIMIT_RPM <= 0:
        return True, None, 0
    now = time.monotonic()
    win = RATE_WINDOWS.setdefault(key_id, deque())
    while win and now - win[0] >= 60.0:
        win.popleft()
    if len(win) >= RATE_LIMIT_RPM:
        retry_after = max(1, int(60.0 - (now - win[0])))
        return False, 0, retry_after
    win.append(now)
    return True, max(0, RATE_LIMIT_RPM - len(win)), 0


def client_ip(request):
    return (request.headers.get("CF-Connecting-IP")
            or request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
            or request.remote or "-")


def extract_key(request):
    auth = request.headers.get("Authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return (request.headers.get("X-API-Key") or request.headers.get("api-key") or "").strip()


def match_api_key(request):
    provided = extract_key(request)
    if INTERNAL_KEY and provided and hmac.compare_digest(provided.encode(), INTERNAL_KEY.encode()):
        return True, INTERNAL_KEY_ID
    if not API_KEYS:
        return True, "open"
    p_bytes = provided.encode()
    for key in API_KEYS:
        if hmac.compare_digest(p_bytes, key.encode()):
            return True, mask_key(key)
    return False, "invalid"


def extract_tokens_from_tail(tail_bytes):
    text = tail_bytes.decode("utf-8", errors="ignore")
    prompt_t, comp_t = 0, 0
    for line in reversed(text.splitlines()):
        s = line.strip()
        if not s:
            continue
        if s.startswith("data:"):
            s = s[5:].strip()
        if not s or s == "[DONE]" or not s.startswith("{"):
            continue
        try:
            obj = json.loads(s)
        except Exception:
            continue
        usage = obj.get("usage") if isinstance(obj, dict) else None
        if isinstance(usage, dict) and ("prompt_tokens" in usage or "completion_tokens" in usage):
            return int(usage.get("prompt_tokens") or 0), int(usage.get("completion_tokens") or 0)
        if isinstance(obj, dict) and ("prompt_eval_count" in obj or "eval_count" in obj):
            return int(obj.get("prompt_eval_count") or 0), int(obj.get("eval_count") or 0)
    return prompt_t, comp_t


def error_response(status, message, code, extra_headers=None):
    body = {"error": {"message": message, "type": "invalid_request_error", "code": code}}
    headers = dict(CORS)
    if status == 401:
        headers["WWW-Authenticate"] = "Bearer"
    if extra_headers:
        headers.update(extra_headers)
    return web.json_response(body, status=status, headers=headers)


async def proxy(request):
    started = time.time()
    status = 0
    key_id = "public"
    model_name = ""
    prompt_tokens, comp_tokens = 0, 0
    track_metric = False
    try:
        if request.method == "OPTIONS":
            status = 204
            return web.Response(status=204, headers=CORS)
        if request.path == "/healthz":
            status = 200
            return web.json_response(
                {"status": "ok", "auth": bool(API_KEYS), "rate_limit_rpm": RATE_LIMIT_RPM, "thinking_mode": THINKING_MODE},
                headers=CORS
            )
        if request.path == "/metrics":
            is_local = (request.remote in ("127.0.0.1", "::1")) and not any(h in request.headers for h in PROXY_HEADERS)
            ok_key, _ = match_api_key(request)
            if not (is_local or ok_key):
                status = 401
                return error_response(401, "Invalid or missing API key.", "invalid_api_key")
            status = 200
            return web.json_response({"rate_limit_rpm": RATE_LIMIT_RPM, "keys": METRICS}, headers=CORS)

        if request.path not in PUBLIC_PATHS:
            ok_key, key_id = match_api_key(request)
            if not ok_key:
                status = 401
                return error_response(401, "Invalid or missing API key.", "invalid_api_key")
            track_metric = True
            allowed, remaining, retry_after = check_rate_limit(key_id)
            if not allowed:
                status = 429
                return error_response(
                    429, f"Rate limit exceeded ({RATE_LIMIT_RPM} requests/minute).", "rate_limit_exceeded",
                    {"Retry-After": str(retry_after), "X-RateLimit-Limit": str(RATE_LIMIT_RPM), "X-RateLimit-Remaining": "0"}
                )
        else:
            remaining = None

        orig_body = b"" if request.method in ("GET", "HEAD") else await request.read()
        candidates = [orig_body]
        if orig_body and len(orig_body) < 2 * 1024 * 1024 and request.content_type == "application/json":
            try:
                model_name = str(json.loads(orig_body).get("model") or "")
            except Exception:
                pass
            if request.method == "POST":
                candidates = build_thinking_candidates(request.path, orig_body, THINKING_MODE)

        headers = {k: v for k, v in request.headers.items() if k.lower() not in REQ_DROP}
        session = request.app["session"]
        resp = None
        tail = bytearray()

        async def _forward_upstream(req_body, allow_400_retry):
            nonlocal status, resp, prompt_tokens, comp_tokens
            async with session.request(request.method, UPSTREAM + request.path_qs, headers=headers,
                                       data=req_body or None, allow_redirects=False) as upstream:
                if upstream.status == 400 and allow_400_retry:
                    await upstream.read()
                    return None
                status = upstream.status
                out_headers = {k: v for k, v in upstream.headers.items()
                               if k.lower() not in RESP_DROP and not k.lower().startswith("access-control-")}
                out_headers.update(CORS)
                if "text/event-stream" in (upstream.headers.get("Content-Type") or "").lower():
                    out_headers["X-Accel-Buffering"] = "no"
                if RATE_LIMIT_RPM > 0 and remaining is not None:
                    out_headers["X-RateLimit-Limit"] = str(RATE_LIMIT_RPM)
                    out_headers["X-RateLimit-Remaining"] = str(remaining)
                resp = web.StreamResponse(status=upstream.status, headers=out_headers)
                await resp.prepare(request)
                async for chunk in upstream.content.iter_any():
                    await resp.write(chunk)
                    if track_metric and status == 200:
                        tail.extend(chunk)
                        if len(tail) > 16384:
                            del tail[:-16384]
                await resp.write_eof()
                if track_metric and tail:
                    prompt_tokens, comp_tokens = extract_tokens_from_tail(bytes(tail))
                return resp

        try:
            result = None
            for idx, cand_body in enumerate(candidates):
                allow_retry = (idx + 1 < len(candidates))
                result = await _forward_upstream(cand_body, allow_400_retry=allow_retry)
                if result is not None:
                    break
            return result
        except asyncio.CancelledError:
            status = 499
            raise
        except ConnectionError:
            status = 499
            if resp is not None and resp.prepared:
                return resp
            return web.Response(status=499)
        except ClientError as e:
            if resp is not None and resp.prepared:
                return resp
            status = 502
            return error_response(502, f"Upstream Ollama unavailable: {e}", "upstream_unavailable")
    finally:
        elapsed = time.time() - started
        if track_metric:
            record_metric(key_id, status, elapsed, model_name, prompt_tokens, comp_tokens)
        logger.info("%s %s %s %s %s %.2fs", client_ip(request), key_id, request.method, request.path, status, elapsed)


async def metrics_flusher(app):
    while True:
        await asyncio.sleep(15)
        await asyncio.to_thread(save_metrics)


async def on_startup(app):
    load_existing_metrics()
    app["session"] = ClientSession(
        timeout=ClientTimeout(total=None, sock_connect=15, sock_read=None),
        connector=TCPConnector(limit=0, keepalive_timeout=60),
        auto_decompress=False
    )
    app["flusher"] = asyncio.create_task(metrics_flusher(app))


async def on_cleanup(app):
    app["flusher"].cancel()
    try:
        await app["flusher"]
    except asyncio.CancelledError:
        pass
    save_metrics()
    await app["session"].close()


app = web.Application(client_max_size=1024 ** 3)
app.on_startup.append(on_startup)
app.on_cleanup.append(on_cleanup)
app.router.add_route("*", "/{tail:.*}", proxy)

if __name__ == "__main__":
    web.run_app(app, host="127.0.0.1", port=PORT, access_log=None, print=None)
'''


def resolve_api_keys(base_dir):
    key_file = base_dir / "security" / "gateway_api_keys.json"
    key_file.parent.mkdir(parents=True, exist_ok=True)
    if CUSTOM_API_KEYS.strip():
        keys = [k.strip() for k in CUSTOM_API_KEYS.split(",") if k.strip()]
        if ROTATE_API_KEY:
            log("INFO", "ROTATE_API_KEY ignored because CUSTOM_API_KEYS is set.")
        if any(len(k) < 16 for k in keys):
            log("WARN", "One or more custom API keys are shorter than 16 characters; use longer keys for stronger security.")
        return keys, "custom (form)"
    stored = {}
    if key_file.exists():
        try:
            stored = json.loads(key_file.read_text(encoding="utf-8"))
        except Exception:
            stored = {}
    if ROTATE_API_KEY or not stored.get("keys"):
        keys = ["sk-" + secrets.token_hex(24)]
        key_file.write_text(json.dumps({"keys": keys, "created_at": datetime.now().isoformat()}, indent=2), encoding="utf-8")
        return keys, "newly generated (saved to Drive)"
    return stored["keys"], "persisted in Drive"


def launch_api_gateway(state, logs_dir, expose_public_api=True):
    """
    Always launches the lightweight API Gateway on 127.0.0.1:11435 in front of Ollama.
    Generates a fresh per-session rate-limit-exempt GATEWAY_INTERNAL_KEY ('webui-internal')
    for Open WebUI and LibreChat while keeping external API keys and quotas fully isolated.
    """
    base_dir = Path(state["drive_workspace"])
    thinking_mode = state.get("thinking_mode") or "Auto (Model Default)"
    if expose_public_api and not ENABLE_API_KEY_AUTH and int(RATE_LIMIT_RPM) == 0:
        log("WARN", "API key auth and rate limiting are DISABLED: anyone with the API URL can access this server.")

    keys, source = resolve_api_keys(base_dir) if ENABLE_API_KEY_AUTH else ([], "disabled (open gateway)")
    internal_key = "sk-internal-" + secrets.token_hex(24)
    ensure_pip_packages([("aiohttp", "aiohttp")])
    GATEWAY_SCRIPT.write_text(GATEWAY_CODE, encoding="utf-8")
    LOCAL_LOG_DIR.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env.update({
        "GATEWAY_UPSTREAM": OLLAMA_API,
        "GATEWAY_PORT": str(GATEWAY_PORT),
        "GATEWAY_API_KEYS": ",".join(keys),
        "GATEWAY_INTERNAL_KEY": internal_key,
        "GATEWAY_RATE_LIMIT_RPM": str(int(RATE_LIMIT_RPM)),
        "GATEWAY_THINKING_MODE": thinking_mode,
        "GATEWAY_ACCESS_LOG": str(LOCAL_LOG_DIR / "gateway_access.log"),
        "GATEWAY_USAGE_FILE": str(logs_dir / "gateway_usage.json")
    })
    gw_log = LOCAL_LOG_DIR / "gateway_server.log"
    with open(gw_log, "a") as lf:
        proc = subprocess.Popen([sys.executable, str(GATEWAY_SCRIPT)], stdout=lf, stderr=subprocess.STDOUT,
                                env=env, start_new_session=True)
    if not wait_for_local_port(GATEWAY_PORT, timeout=30, path="/healthz", proc=proc):
        print(tail_file(gw_log))
        raise RuntimeSetupError(
            "API Gateway Failed to Start",
            f"Port {GATEWAY_PORT} did not respond within 30 seconds.",
            [f"Inspect log at {gw_log}.", "Re-run Cell 2."]
        )

    if keys:
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{GATEWAY_PORT}/v1/models", timeout=5)
            log("WARN", "Security self-test: unauthenticated request was not rejected.")
        except urllib.error.HTTPError as e:
            if e.code == 401:
                log("OK", "Security self-test passed: unauthenticated request rejected (401).")
        except Exception:
            pass
    rpm_text = f"{int(RATE_LIMIT_RPM)} req/min" if int(RATE_LIMIT_RPM) > 0 else "unlimited"
    log("OK", f"API Gateway active on port {GATEWAY_PORT} (API key: {source} | rate limit: {rpm_text} | thinking: {thinking_mode}).")
    return proc.pid, GATEWAY_PORT, keys, source, internal_key


# ----------------------------------------------------------------------------
# Service 2: Open WebUI (Isolated Venv + Native Thinking UI via Gateway :11435)
# ----------------------------------------------------------------------------
def build_openwebui_env(data_dir, secret_key, gateway_api_key="ollama", gateway_url=None, app_title=None, allow_signup=None):
    """Builds Open WebUI runtime environment wired strictly through the local API Gateway (:11435)."""
    gw_base = (gateway_url or GATEWAY_API).rstrip("/")
    title = (app_title if app_title is not None else APP_TITLE).strip() or "Bamboysan LLM"
    signup = ALLOW_PUBLIC_REGISTRATION if allow_signup is None else bool(allow_signup)
    return {
        "HOST": "127.0.0.1",
        "PORT": str(OPENWEBUI_PORT),
        "DATA_DIR": str(data_dir),
        "WEBUI_SECRET_KEY": str(secret_key),
        "WEBUI_NAME": title,
        "WEBUI_AUTH": "true",
        "ENABLE_SIGNUP": "true" if signup else "false",
        "ENABLE_PERSISTENT_CONFIG": "false",
        "DEFAULT_USER_ROLE": "user",
        "ENABLE_OLLAMA_API": "false",
        "OLLAMA_BASE_URL": "",
        "ENABLE_OPENAI_API": "true",
        "OPENAI_API_BASE_URL": f"{gw_base}/v1",
        "OPENAI_API_KEY": str(gateway_api_key or "ollama"),
        "ANONYMIZED_TELEMETRY": "false",
        "DO_NOT_TRACK": "true",
        "SCARF_NO_ANALYTICS": "true"
    }


def resolve_openwebui_command(venv_dir=None):
    """Returns the launch command inside OPENWEBUI_VENV_DIR without touching global Colab packages."""
    vdir = Path(venv_dir) if venv_dir is not None else OPENWEBUI_VENV_DIR
    ow_bin = vdir / "bin" / "open-webui"
    if ow_bin.exists():
        return [str(ow_bin), "serve", "--host", "127.0.0.1", "--port", str(OPENWEBUI_PORT)]
    return [str(vdir / "bin" / "python"), "-m", "open_webui", "serve", "--host", "127.0.0.1", "--port", str(OPENWEBUI_PORT)]


def ensure_openwebui(base_dir):
    """Installs open-webui strictly inside isolated OPENWEBUI_VENV_DIR (preferring uv, falling back to stdlib venv)."""
    ow_bin = OPENWEBUI_VENV_DIR / "bin" / "open-webui"
    venv_py = OPENWEBUI_VENV_DIR / "bin" / "python"
    if ow_bin.exists():
        log("OK", f"Open WebUI already installed in isolated venv ({OPENWEBUI_VENV_DIR}).")
        return

    LOCAL_LOG_DIR.mkdir(parents=True, exist_ok=True)
    install_log = LOCAL_LOG_DIR / "openwebui_install.log"
    cache_root = base_dir / "service_cache" if CACHE_BUILD_IN_DRIVE else None
    uv_cache = (cache_root / "uv_cache") if cache_root else None
    pip_cache = (cache_root / "pip_cache") if cache_root else None
    if uv_cache:
        uv_cache.mkdir(parents=True, exist_ok=True)
    if pip_cache:
        pip_cache.mkdir(parents=True, exist_ok=True)

    log("INFO", f"Setting up isolated Open WebUI venv at {OPENWEBUI_VENV_DIR} (keeps Colab global packages clean) ...")
    uv_bin = shutil.which("uv")
    if not uv_bin:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "uv"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        uv_bin = shutil.which("uv")

    installed_via_uv = False
    if uv_bin:
        try:
            if not venv_py.exists():
                run_logged([uv_bin, "venv", str(OPENWEBUI_VENV_DIR)], install_log, label="uv venv openwebui")
            uv_cmd = [uv_bin, "pip", "install", "--python", str(venv_py)]
            if uv_cache:
                uv_cmd.extend(["--cache-dir", str(uv_cache)])
            uv_cmd.append("open-webui")
            log("INFO", "Installing open-webui into isolated venv via uv ...")
            run_logged(uv_cmd, install_log, label="uv pip install open-webui")
            installed_via_uv = True
        except Exception as e:
            log("WARN", f"uv isolated install failed ({e}); falling back to python -m venv + pip ...")

    if not installed_via_uv:
        if not venv_py.exists():
            shutil.rmtree(OPENWEBUI_VENV_DIR, ignore_errors=True)
            run_logged([sys.executable, "-m", "venv", str(OPENWEBUI_VENV_DIR)], install_log, label="python -m venv openwebui")
        venv_pip = OPENWEBUI_VENV_DIR / "bin" / "pip"
        pip_cmd = [str(venv_pip), "install", "-q"]
        if pip_cache:
            pip_cmd.extend(["--cache-dir", str(pip_cache)])
        pip_cmd.append("open-webui")
        log("INFO", "Installing open-webui into isolated venv via pip ...")
        run_logged(pip_cmd, install_log, label="venv pip install open-webui")

    log("OK", f"Open WebUI ready in isolated venv ({OPENWEBUI_VENV_DIR}).")


def launch_openwebui(state, logs_dir, gateway_api_key="ollama"):
    """Launches Open WebUI from isolated OPENWEBUI_VENV_DIR on port 8080 wired through API Gateway :11435."""
    ensure_system_tools("zstd", "curl")
    base_dir = Path(state["drive_workspace"])
    ow_drive_dir = base_dir / "openwebui_data"
    ow_drive_dir.mkdir(parents=True, exist_ok=True)
    LOCAL_OPENWEBUI_DIR.mkdir(parents=True, exist_ok=True)

    ensure_openwebui(base_dir)

    db_archive = ow_drive_dir / "openwebui_backup.tar.zst"
    prev_archive = ow_drive_dir / "openwebui_backup.prev.tar.zst"
    if not (LOCAL_OPENWEBUI_DIR / "webui.db").exists():
        restored = False
        for candidate, label in ((db_archive, "primary"), (prev_archive, "previous generation")):
            if verify_zst_archive(candidate):
                log("INFO", f"Restoring Open WebUI data ({label}: {candidate.name}) ...")
                res = subprocess.run(["tar", "-I", "zstd", "-xf", str(candidate), "-C", str(LOCAL_OPENWEBUI_DIR)], check=False)
                if res.returncode == 0:
                    restored = True
                    break
        if not restored and (ow_drive_dir / "webui.db").exists():
            shutil.copy2(ow_drive_dir / "webui.db", LOCAL_OPENWEBUI_DIR / "webui.db")

    secret_file = ow_drive_dir / "secret_key.txt"
    secret_key = ""
    if secret_file.exists():
        try:
            secret_key = secret_file.read_text(encoding="utf-8").strip()
        except Exception:
            secret_key = ""
    if not secret_key:
        secret_key = secrets.token_hex(32)
        secret_file.write_text(secret_key + "\n", encoding="utf-8")

    ow_env = os.environ.copy()
    ow_env.update(build_openwebui_env(
        LOCAL_OPENWEBUI_DIR, secret_key,
        gateway_api_key=gateway_api_key,
        gateway_url=GATEWAY_API,
        app_title=APP_TITLE,
        allow_signup=ALLOW_PUBLIC_REGISTRATION
    ))

    LOCAL_LOG_DIR.mkdir(parents=True, exist_ok=True)
    ow_log = LOCAL_LOG_DIR / "openwebui_server.log"
    cmd = resolve_openwebui_command(OPENWEBUI_VENV_DIR)
    log("INFO", f"Starting Open WebUI on port {OPENWEBUI_PORT} (venv -> {OPENWEBUI_VENV_DIR} | backend -> {GATEWAY_API}/v1) ...")
    with open(ow_log, "a") as lf:
        proc = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT, env=ow_env, start_new_session=True)

    if not wait_for_local_port(OPENWEBUI_PORT, timeout=180, path="/health", proc=proc):
        print(tail_file(ow_log, 30))
        raise RuntimeSetupError(
            "Open WebUI Failed to Start",
            f"Open WebUI did not respond on port {OPENWEBUI_PORT} within 180 seconds.",
            [f"Inspect log at {ow_log}.", "Re-run Cell 2."]
        )

    stop_evt = threading.Event()
    sys._openwebui_sync_stop_event = stop_evt

    def _ow_sync_worker():
        while not stop_evt.wait(int(SYNC_INTERVAL_SEC)):
            try:
                sync_openwebui_once(base_dir)
            except Exception:
                pass

    threading.Thread(target=_ow_sync_worker, daemon=True).start()
    log("OK", f"Open WebUI active on port {OPENWEBUI_PORT} (2-generation SQLite backup every {SYNC_INTERVAL_SEC}s).")
    return proc.pid, {
        "data_dir": str(ow_drive_dir),
        "db_archive": str(db_archive),
        "title": APP_TITLE.strip() or "Bamboysan LLM"
    }


# ----------------------------------------------------------------------------
# Service 3: LibreChat (Wired through Gateway :11435)
# ----------------------------------------------------------------------------
def ensure_nodejs():
    current = subprocess.run(["node", "-v"], capture_output=True, text=True).stdout.strip() if shutil.which("node") else ""
    if not current.startswith(("v20.", "v22.", "v24.")):
        log("INFO", f"Installing Node.js {NODE_VERSION} LTS ...")
        url = f"https://nodejs.org/dist/{NODE_VERSION}/node-{NODE_VERSION}-linux-x64.tar.xz"
        subprocess.run(["curl", "-fsSL", url, "-o", "/content/node.tar.xz"], check=True)
        subprocess.run("tar -xJf /content/node.tar.xz -C /usr/local --strip-components=1 && rm -f /content/node.tar.xz",
                       shell=True, check=True)
        current = subprocess.run(["node", "-v"], capture_output=True, text=True).stdout.strip()
    log("OK", f"Node.js {current}")


def ensure_mongodb(logs_dir, db_archive, prev_archive):
    LOCAL_MONGO_DIR.mkdir(parents=True, exist_ok=True)
    ensure_pip_packages([("pymongo", "pymongo"), ("bcrypt", "bcrypt")])
    if shutil.which("mongod") is None:
        os_version = "22"
        try:
            for line in Path("/etc/os-release").read_text().splitlines():
                if line.startswith("VERSION_ID="):
                    os_version = line.split("=", 1)[1].strip('"').split(".")[0]
        except Exception:
            pass
        installed = False
        for url in MONGO_URLS.get(os_version, MONGO_URLS["22"]):
            log("INFO", f"Installing local MongoDB ({url.rsplit('/', 1)[-1]}) ...")
            res = subprocess.run(f'curl -fsSL "{url}" -o /content/mongodb.tgz && '
                                 f'tar -xzf /content/mongodb.tgz -C /usr/local --strip-components=1',
                                 shell=True, stderr=subprocess.DEVNULL)
            Path("/content/mongodb.tgz").unlink(missing_ok=True)
            if res.returncode == 0 and shutil.which("mongod"):
                installed = True
                break
        if not installed:
            raise RuntimeSetupError(
                "MongoDB Installation Failed",
                "Could not download the MongoDB binary.",
                ["Verify Colab network connectivity and re-run Cell 2."]
            )

    if not any(LOCAL_MONGO_DIR.iterdir()):
        for candidate, label in ((db_archive, "primary"), (prev_archive, "previous generation")):
            if verify_zst_archive(candidate):
                log("INFO", f"Restoring chat database ({label}: {candidate.name}) ...")
                res = subprocess.run(["tar", "-I", "zstd", "-xf", str(candidate), "-C", str(LOCAL_MONGO_DIR)], check=False)
                if res.returncode == 0:
                    break
                shutil.rmtree(LOCAL_MONGO_DIR, ignore_errors=True)
                LOCAL_MONGO_DIR.mkdir(parents=True, exist_ok=True)

    LOCAL_LOG_DIR.mkdir(parents=True, exist_ok=True)
    mongo_log = LOCAL_LOG_DIR / "mongodb.log"
    res = subprocess.run(
        ["mongod", "--dbpath", str(LOCAL_MONGO_DIR), "--logpath", str(mongo_log), "--logappend",
         "--bind_ip", "127.0.0.1", "--port", "27017", "--fork"],
        capture_output=True, text=True
    )
    if res.returncode != 0:
        print(tail_file(mongo_log))
        raise RuntimeSetupError(
            "MongoDB Failed to Start",
            "mongod failed to start on port 27017.",
            [f"Inspect log at {mongo_log}.", "Re-run Cell 2."]
        )
    log("OK", "MongoDB online at 127.0.0.1:27017")


def resolve_librechat_ref():
    """Fetches the latest stable LibreChat release tag (vX.Y.Z), falling back to main."""
    try:
        req = urllib.request.Request(
            "https://api.github.com/repos/danny-avila/LibreChat/releases?per_page=30",
            headers={"User-Agent": APP_NAME, "Accept": "application/vnd.github+json"}
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            for rel in json.loads(resp.read().decode("utf-8")):
                tag = rel.get("tag_name", "")
                if not rel.get("draft") and not rel.get("prerelease") and re.fullmatch(r"v\d+\.\d+\.\d+", tag):
                    return tag
    except Exception:
        pass
    return "main"


def ensure_librechat_build(cache_archive, legacy_cache, logs_dir):
    index_html = LIBRECHAT_DIR / "client" / "dist" / "index.html"
    version_file = LIBRECHAT_DIR / ".runtime_version"
    LOCAL_LOG_DIR.mkdir(parents=True, exist_ok=True)
    build_log = LOCAL_LOG_DIR / "librechat_build.log"

    if UPGRADE_LIBRECHAT and LIBRECHAT_DIR.exists():
        log("INFO", "Upgrade mode: removing local LibreChat build ...")
        shutil.rmtree(LIBRECHAT_DIR)

    if not (index_html.exists() and (LIBRECHAT_DIR / "node_modules").exists()):
        active_cache = cache_archive if cache_archive.exists() else (legacy_cache if legacy_cache.exists() else None)
        if CACHE_BUILD_IN_DRIVE and active_cache is not None and not UPGRADE_LIBRECHAT:
            log("INFO", f"Restoring LibreChat build cache from Drive ({active_cache.name}) ...")
            if LIBRECHAT_DIR.exists():
                shutil.rmtree(LIBRECHAT_DIR)
            subprocess.run(["tar", "-I", "zstd", "-xf", str(active_cache), "-C", "/content"], check=False)

        if not index_html.exists():
            ref = resolve_librechat_ref()
            log("INFO", f"Building LibreChat {ref} from source (initial build takes ~3-6 minutes) ...")
            if LIBRECHAT_DIR.exists():
                shutil.rmtree(LIBRECHAT_DIR)
            run_logged(["git", "clone", "--depth", "1", "--branch", ref,
                        "https://github.com/danny-avila/LibreChat.git", str(LIBRECHAT_DIR)],
                       build_log, label="git clone LibreChat")
            build_env = os.environ.copy()
            build_env.update({"HUSKY": "0", "NODE_OPTIONS": "--max-old-space-size=8192", "CI": "true"})
            run_logged("npm ci --no-audit --no-fund", build_log, cwd=str(LIBRECHAT_DIR), env=build_env, label="npm ci")
            run_logged("npm run frontend", build_log, cwd=str(LIBRECHAT_DIR), env=build_env, label="npm run frontend")
            version_file.write_text(ref, encoding="utf-8")
            log("OK", "LibreChat build completed.")
            if CACHE_BUILD_IN_DRIVE:
                log("INFO", "Saving build cache to Google Drive ...")
                local_tmp = Path("/content/librechat_build_cache.tmp.tar.zst")
                res = subprocess.run(
                    ["tar", "-I", "zstd -1 -T0", "--exclude=LibreChat/.env", "--exclude=LibreChat/librechat.yaml",
                     "-cf", str(local_tmp), "-C", "/content", "LibreChat"],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
                )
                if res.returncode == 0:
                    drive_tmp = cache_archive.with_suffix(".tmp")
                    try:
                        shutil.copyfile(local_tmp, drive_tmp)
                        drive_tmp.replace(cache_archive)
                        log("OK", f"Build cache saved: {cache_archive}")
                    except Exception as e:
                        drive_tmp.unlink(missing_ok=True)
                        log("WARN", f"Failed to copy build cache to Drive: {e}")
                local_tmp.unlink(missing_ok=True)

    version = version_file.read_text(encoding="utf-8").strip() if version_file.exists() else "unknown"
    log("OK", f"LibreChat ready (version {version}).")
    return version


def link_persistent_dir(app_path, drive_path):
    drive_path.mkdir(parents=True, exist_ok=True)
    app_path.parent.mkdir(parents=True, exist_ok=True)
    if app_path.is_symlink():
        if Path(os.readlink(app_path)) == drive_path:
            return
        app_path.unlink()
    elif app_path.exists():
        for item in app_path.iterdir():
            dest = drive_path / item.name
            if not dest.exists():
                shutil.move(str(item), str(dest))
        shutil.rmtree(app_path, ignore_errors=True)
    app_path.symlink_to(drive_path, target_is_directory=True)


def resolve_admin_credentials(lc_drive_dir):
    cred_file = lc_drive_dir / "admin_credentials.json"
    stored = {}
    if cred_file.exists():
        try:
            stored = json.loads(cred_file.read_text(encoding="utf-8"))
        except Exception:
            stored = {}
    email = (LIBRECHAT_EMAIL.strip() or stored.get("email") or "admin@local.ai").lower()
    username = re.sub(r"[^a-z0-9_.-]", "", (LIBRECHAT_USERNAME.strip() or email.split("@")[0]).lower()) or "admin"
    name = LIBRECHAT_ADMIN_NAME.strip() or "Administrator"
    password = LIBRECHAT_PASSWORD.strip()
    source = "form"
    if not password:
        if stored.get("email") == email and stored.get("password"):
            password, source = stored["password"], "persisted in Drive"
        else:
            password, source = secrets.token_urlsafe(14), "auto-generated"
    if not 8 <= len(password) <= 128:
        raise RuntimeSetupError(
            "Invalid LibreChat Password",
            f"LIBRECHAT_PASSWORD length ({len(password)}) must be between 8 and 128 characters.",
            ["Enter a password of at least 8 characters or leave blank to auto-generate one."]
        )
    if len(name) < 3:
        name = "Administrator"
    creds = {"email": email, "username": username, "name": name, "password": password}
    cred_file.write_text(json.dumps({**creds, "updated_at": datetime.now().isoformat()}, indent=2), encoding="utf-8")
    return creds, source


def admin_exists(email):
    from pymongo import MongoClient
    client = MongoClient("mongodb://127.0.0.1:27017/", serverSelectionTimeoutMS=5000)
    try:
        return client["LibreChat"]["users"].find_one({"email": email}) is not None
    finally:
        client.close()


def write_librechat_config(state, models, keys, allow_registration, gateway_api_key="ollama", gateway_url=None):
    yaml_path = LIBRECHAT_DIR / "librechat.yaml"
    gw_base = (gateway_url or GATEWAY_API).rstrip("/")
    lc_api_key = str(gateway_api_key or "ollama")
    default_models = models or [state.get("active_model") or "model:latest"]
    footer = f"  customFooter: {json.dumps(CUSTOM_FOOTER.strip())}\n" if CUSTOM_FOOTER.strip() else ""
    yaml_path.write_text(f"""version: {LIBRECHAT_CONFIG_VERSION}
cache: true
interface:
  prompts: true
  bookmarks: true
  multiConvo: true
  agents: true
{footer}endpoints:
  custom:
    - name: "Ollama"
      apiKey: {json.dumps(lc_api_key)}
      baseURL: "{gw_base}/v1/"
      models:
        default: {json.dumps(default_models)}
        fetch: true
      titleConvo: true
      titleModel: "current_model"
      summarize: false
      summaryModel: "current_model"
      forcePrompt: false
      modelDisplayLabel: "Ollama"
""", encoding="utf-8")

    env = {
        "HOST": "127.0.0.1",
        "PORT": str(LIBRECHAT_PORT),
        "NODE_ENV": "production",
        "MONGO_URI": "mongodb://127.0.0.1:27017/LibreChat",
        "CONFIG_PATH": str(yaml_path),
        "ENDPOINTS": "custom,agents",
        "APP_TITLE": APP_TITLE.strip() or "LibreChat",
        "ALLOW_REGISTRATION": "true" if allow_registration else "false",
        "ALLOW_EMAIL_LOGIN": "true",
        "ALLOW_SOCIAL_LOGIN": "false",
        "ALLOW_SOCIAL_REGISTRATION": "false",
        "ALLOW_PASSWORD_RESET": "false",
        "ALLOW_UNVERIFIED_EMAIL_LOGIN": "true",
        "SEARCH": "false",
        "NO_INDEX": "true",
        "TRUST_PROXY": "1",
        "DEBUG_LOGGING": "false",
        "CREDS_KEY": keys["CREDS_KEY"],
        "CREDS_IV": keys["CREDS_IV"],
        "JWT_SECRET": keys["JWT_SECRET"],
        "JWT_REFRESH_SECRET": keys["JWT_REFRESH_SECRET"],
        "SESSION_EXPIRY": "86400000",
        "REFRESH_TOKEN_EXPIRY": "604800000"
    }
    (LIBRECHAT_DIR / ".env").write_text("\n".join(format_env_line(k, v) for k, v in env.items()) + "\n", encoding="utf-8")


def start_librechat_backend(log_path):
    run_env = os.environ.copy()
    run_env["NODE_ENV"] = "production"
    with open(log_path, "a") as lf:
        proc = subprocess.Popen(["node", "api/server/index.js"], cwd=str(LIBRECHAT_DIR), stdout=lf,
                                stderr=subprocess.STDOUT, env=run_env, start_new_session=True)
    if not wait_for_local_port(LIBRECHAT_PORT, timeout=120, path="/health", proc=proc):
        print(tail_file(log_path, 30))
        raise RuntimeSetupError(
            "LibreChat Failed to Start",
            f"LibreChat backend did not respond on port {LIBRECHAT_PORT}.",
            [f"Inspect log at {log_path}.", "Re-run Cell 2 or enable UPGRADE_LIBRECHAT."]
        )
    return proc


def stop_process(proc):
    kill_process_tree(proc.pid)
    try:
        proc.wait(timeout=20)
    except Exception:
        kill_process_tree(proc.pid, signal.SIGKILL)
    for _ in range(20):
        if not port_listening(LIBRECHAT_PORT):
            break
        time.sleep(0.5)


def register_admin(creds):
    payload = json.dumps({
        "name": creds["name"], "username": creds["username"], "email": creds["email"],
        "password": creds["password"], "confirm_password": creds["password"]
    }).encode("utf-8")
    req = urllib.request.Request(f"http://127.0.0.1:{LIBRECHAT_PORT}/api/auth/register", data=payload,
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15):
            return True, ""
    except urllib.error.HTTPError as e:
        return False, e.read().decode("utf-8", errors="ignore")[:300]
    except Exception as e:
        return False, str(e)


def sync_admin_account(creds):
    """Ensures the admin user has ADMIN role, verified email, and synchronized bcrypt password."""
    import bcrypt
    from pymongo import MongoClient
    client = MongoClient("mongodb://127.0.0.1:27017/", serverSelectionTimeoutMS=5000)
    try:
        users = client["LibreChat"]["users"]
        doc = users.find_one({"email": creds["email"]})
        if doc is None:
            return "missing"
        update = {"emailVerified": True, "role": "ADMIN"}
        stored_hash = doc.get("password") or ""
        try:
            valid = bool(stored_hash) and bcrypt.checkpw(creds["password"].encode(), stored_hash.encode())
        except ValueError:
            valid = False
        if not valid:
            update["password"] = bcrypt.hashpw(creds["password"].encode(), bcrypt.gensalt(10)).decode()
        users.update_one({"_id": doc["_id"]}, {"$set": update})
        return "password_synced" if not valid else "ok"
    finally:
        client.close()


def launch_librechat(state, models, gateway_api_key="ollama"):
    ensure_system_tools("zstd", "curl")
    base_dir = Path(state["drive_workspace"])
    logs_dir = base_dir / "logs"
    lc_drive_dir = base_dir / "librechat_data"
    md_dir = base_dir / "outputs" / "librechat_markdown"
    json_dir = base_dir / "chat_history" / "librechat_json"
    cache_archive = base_dir / "service_cache" / "librechat_build_cache.tar.zst"
    legacy_cache = lc_drive_dir / "librechat_build_cache.tar.zst"
    db_archive = lc_drive_dir / "mongodb_backup.tar.zst"
    prev_archive = lc_drive_dir / "mongodb_backup.prev.tar.zst"
    keys_file = lc_drive_dir / "security_keys.json"
    for d in (logs_dir, lc_drive_dir, md_dir, json_dir, cache_archive.parent):
        d.mkdir(parents=True, exist_ok=True)

    ensure_mongodb(logs_dir, db_archive, prev_archive)
    ensure_nodejs()
    version = ensure_librechat_build(cache_archive, legacy_cache, logs_dir)

    req_keys = ("CREDS_KEY", "CREDS_IV", "JWT_SECRET", "JWT_REFRESH_SECRET")
    keys = {}
    if keys_file.exists():
        try:
            loaded_keys = json.loads(keys_file.read_text(encoding="utf-8"))
            if isinstance(loaded_keys, dict) and all(loaded_keys.get(k) for k in req_keys):
                keys = loaded_keys
        except Exception:
            keys = {}
    if not keys:
        keys = {
            "CREDS_KEY": secrets.token_hex(32), "CREDS_IV": secrets.token_hex(16),
            "JWT_SECRET": secrets.token_hex(32), "JWT_REFRESH_SECRET": secrets.token_hex(32)
        }
        write_json_atomic(keys_file, keys)

    link_persistent_dir(LIBRECHAT_DIR / "client" / "public" / "images", lc_drive_dir / "uploads")
    link_persistent_dir(LIBRECHAT_DIR / "uploads", lc_drive_dir / "files")

    creds, pwd_source = resolve_admin_credentials(lc_drive_dir)
    has_admin = admin_exists(creds["email"])
    LOCAL_LOG_DIR.mkdir(parents=True, exist_ok=True)
    lc_log = LOCAL_LOG_DIR / "librechat_server.log"

    write_librechat_config(
        state, models, keys,
        allow_registration=(ALLOW_PUBLIC_REGISTRATION or not has_admin),
        gateway_api_key=gateway_api_key,
        gateway_url=GATEWAY_API
    )
    proc = start_librechat_backend(lc_log)

    if not has_admin:
        ok, detail = register_admin(creds)
        if ok:
            log("OK", f"Admin account created: {creds['email']}")
        else:
            log("WARN", f"Admin API registration failed: {detail}")
        if not ALLOW_PUBLIC_REGISTRATION:
            log("INFO", "Closing public registration and reloading LibreChat ...")
            stop_process(proc)
            write_librechat_config(
                state, models, keys,
                allow_registration=False,
                gateway_api_key=gateway_api_key,
                gateway_url=GATEWAY_API
            )
            proc = start_librechat_backend(lc_log)

    account_status = sync_admin_account(creds)
    if account_status == "missing":
        log("WARN", "Admin account not found in MongoDB. Inspect the LibreChat log.")
    elif account_status == "password_synced":
        log("OK", "Admin account password synchronized with configuration.")
    else:
        log("OK", f"Admin account ready: {creds['email']}")

    stop_evt = threading.Event()
    sys._librechat_sync_stop_event = stop_evt

    def _sync_worker():
        while not stop_evt.wait(int(SYNC_INTERVAL_SEC)):
            try:
                sync_librechat_once(base_dir, export_md=AUTO_EXPORT_LIBRECHAT_MD)
            except Exception:
                pass

    threading.Thread(target=_sync_worker, daemon=True).start()
    log("OK", f"LibreChat active on port {LIBRECHAT_PORT} (backend -> {GATEWAY_API}/v1 | 2-gen backup every {SYNC_INTERVAL_SEC}s).")
    return proc.pid, {
        "version": version,
        "creds": creds,
        "password_source": pwd_source,
        "account_status": account_status,
        "md_dir": str(md_dir),
        "json_dir": str(json_dir),
        "db_archive": str(db_archive)
    }


def build_client_snippets(primary_url, api_key, model, mask_key=None):
    shown_key = format_api_key_for_output(api_key, mask_output=mask_key)
    base_url = f"{primary_url.rstrip('/')}/v1"
    curl_cmd = (
        f'curl -N {base_url}/chat/completions \\\n'
        f'  -H "Authorization: Bearer {shown_key}" \\\n'
        f'  -H "Content-Type: application/json" \\\n'
        f'  -d \'{{"model": "{model}", "stream": true, "messages": [{{"role": "user", "content": "Hello"}}]}}\''
    )
    py_sdk = (
        f'from openai import OpenAI\n\n'
        f'client = OpenAI(base_url="{base_url}", api_key="{shown_key}")\n'
        f'# stream=True prevents Cloudflare ~100s idle timeouts during long thinking chains\n'
        f'stream = client.chat.completions.create(\n'
        f'    model="{model}",\n'
        f'    stream=True,\n'
        f'    messages=[{{"role": "user", "content": "Hello"}}]\n'
        f')\n'
        f'for chunk in stream:\n'
        f'    delta = chunk.choices[0].delta\n'
        f'    if getattr(delta, "content", None):\n'
        f'        print(delta.content, end="", flush=True)'
    )
    json_cfg = json.dumps({
        "provider": "openai-compatible",
        "baseURL": base_url,
        "apiKey": shown_key,
        "model": model,
        "stream": True
    }, indent=2)
    return [
        ("cURL Example (Streaming)", curl_cmd),
        ("OpenAI Python SDK (Streaming)", py_sdk),
        ("Client / IDE JSON Config", json_cfg)
    ]


# ----------------------------------------------------------------------------
# Orchestration
# ----------------------------------------------------------------------------
def cleanup_failed_launch(tracked_pids, is_librechat=False):
    for attr in ("_librechat_sync_stop_event", "_openwebui_sync_stop_event"):
        evt = getattr(sys, attr, None)
        if evt is not None:
            evt.set()
            setattr(sys, attr, None)
    for pid in tracked_pids:
        kill_process_tree(pid)
    if is_librechat and mongod_running() and shutil.which("mongod"):
        subprocess.run(["mongod", "--dbpath", str(LOCAL_MONGO_DIR), "--shutdown"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def run_service_launcher():
    state = load_workspace_state()
    base_dir = Path(state["drive_workspace"])
    ensure_drive_mounted(base_dir)
    logs_dir = base_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)

    stop_all_previous_services(state)
    if STOP_ALL_SERVICES_ONLY:
        render_report("All Services Stopped", "Compute-saving standby mode",
                      [("Status", [("Services & tunnels", ("STOPPED", "warn")), ("Ollama server", "On standby")])])
        return

    models = ensure_ollama_ready(state)
    active_model = state.get("active_model") if state.get("active_model") in models else (models[0] if models else "<model-name>")
    plan = parse_service_selection(SELECT_SERVICE)
    service_code = plan["code"]
    thinking_mode = state.get("thinking_mode") or "Auto (Model Default)"
    tracked_pids = []
    webui_extra = {}
    webui_port = None

    # Step 3: Always launch the unified API Gateway on 127.0.0.1:11435, then optional Web UI
    step3_title = "Starting Unified API Gateway"
    if plan["webui"] == "openwebui":
        step3_title = "Starting Unified API Gateway & Open WebUI"
    elif plan["webui"] == "librechat":
        step3_title = "Starting Unified API Gateway & LibreChat Web UI"
    log_step(3, step3_title)

    try:
        gw_pid, gw_port, api_keys, key_source, internal_key = launch_api_gateway(state, logs_dir, expose_public_api=plan["expose_api"])
        if gw_pid:
            tracked_pids.append(gw_pid)

        if plan["webui"] == "openwebui":
            ow_pid, webui_extra = launch_openwebui(state, logs_dir, gateway_api_key=internal_key)
            tracked_pids.append(ow_pid)
            webui_port = OPENWEBUI_PORT
        elif plan["webui"] == "librechat":
            lc_pid, webui_extra = launch_librechat(state, models, gateway_api_key=internal_key)
            tracked_pids.append(lc_pid)
            webui_port = LIBRECHAT_PORT
    except Exception:
        cleanup_failed_launch(tracked_pids, is_librechat=(plan["webui"] == "librechat"))
        raise

    # Step 4: Open Public Tunnel(s)
    log_step(4, "Opening Public Tunnel(s)" if plan["dual"] else "Opening Public Tunnel")
    endpoints, tunnel_pids, handles = {}, [], {}
    api_endpoints, webui_endpoints = {}, {}
    try:
        if plan["dual"]:
            webui_method, api_method = resolve_dual_tunnel_methods(TUNNEL_METHOD)
            if webui_method != api_method:
                log("INFO", f"Dual Mode tunnel split: Web UI -> {webui_method} | API -> {api_method}")
            webui_endpoints, w_pids, w_handles = start_tunnels_for_port(
                webui_port, logs_dir, check_path="/health",
                method_override=webui_method, label_prefix="Web UI", role="webui"
            )
            tunnel_pids.extend(w_pids)
            api_endpoints, a_pids, a_handles = start_tunnels_for_port(
                gw_port, logs_dir, rewrite_host_header=False, check_path="/healthz",
                method_override=api_method, label_prefix="API", role="api"
            )
            tunnel_pids.extend(a_pids)
            endpoints.update(webui_endpoints)
            endpoints.update(api_endpoints)
            handles.update(w_handles)
            handles.update(a_handles)
            primary_port = webui_port
        elif plan["webui"] is not None:
            webui_endpoints, w_pids, w_handles = start_tunnels_for_port(
                webui_port, logs_dir, check_path="/health", role="webui"
            )
            tunnel_pids.extend(w_pids)
            endpoints.update(webui_endpoints)
            handles.update(w_handles)
            primary_port = webui_port
        else:
            api_endpoints, a_pids, a_handles = start_tunnels_for_port(
                gw_port, logs_dir, rewrite_host_header=False, check_path="/healthz", role="api"
            )
            tunnel_pids.extend(a_pids)
            endpoints.update(api_endpoints)
            handles.update(a_handles)
            primary_port = gw_port
    except Exception:
        tracked_pids.extend(tunnel_pids)
        cleanup_failed_launch(tracked_pids, is_librechat=(plan["webui"] == "librechat"))
        raise
    tracked_pids.extend(tunnel_pids)

    service_meta = {
        "api_port": gw_port,
        "webui_port": webui_port,
        "webui_type": plan["webui"],
        "dual_mode": plan["dual"],
        "thinking_mode": thinking_mode
    }
    watchdog_on = start_tunnel_watchdog(
        service_code, primary_port, active_model, endpoints, tracked_pids, handles, logs_dir, service_meta=service_meta
    )

    write_json_atomic(SERVICE_PID_FILE, {
        "service": service_code, "started_at": datetime.now().isoformat(), "pids": tracked_pids
    })
    write_json_atomic(logs_dir / "active_service.json", {
        "service": service_code, "updated_at": datetime.now().isoformat(),
        "local_port": primary_port, "active_model": active_model,
        **service_meta,
        "watchdog": watchdog_on, "endpoints": endpoints
    })

    ram, vram = get_memory_snapshot()

    def _first_url(ep_dict):
        if not ep_dict:
            return "https://your-domain"
        first = next(iter(ep_dict.values()))
        return first["url"] if first["url"].startswith("https://") else "https://your-domain"

    endpoint_rows = []
    for name, info in endpoints.items():
        if info["url"].startswith("https://"):
            endpoint_rows.append((name, {
                "text": info["url"],
                "badge": ("VERIFIED", "ok") if info["verified"] else ("ACTIVE", "info")
            }))
        else:
            endpoint_rows.append((name, {
                "text": info["url"],
                "badge": ("CONNECTED", "ok") if info["verified"] else ("PENDING", "warn")
            }))
    if plan["dual"]:
        endpoint_rows.append(("Local targets", f"API http://127.0.0.1:{gw_port}  |  Web UI http://127.0.0.1:{webui_port}"))
    else:
        endpoint_rows.append(("Local origin target", f"http://127.0.0.1:{primary_port} (via Gateway :{gw_port})"))
    endpoint_rows.append(("Auto-reconnect watchdog", ("ACTIVE (45s)", "ok") if watchdog_on else ("DISABLED", "info")))

    overview = [
        ("Service", SELECT_SERVICE),
        ("Status", ("ONLINE", "ok")),
        ("Resources", f"RAM {ram} | VRAM {vram}"),
        ("API Gateway", f"http://127.0.0.1:{gw_port} (unified backend)"),
        ("Thinking mode", thinking_mode),
        ("Available models", ", ".join(models) if models else "No models installed (download in Cell 1)")
    ]

    notes = []
    has_ephemeral = any(info.get("mode") in ("trycloudflare", "localhost_run") for info in endpoints.values())
    has_cf = any(info.get("mode") in ("trycloudflare", "named_cloudflare") for info in endpoints.values())
    has_named_cf = any(info.get("mode") == "named_cloudflare" for info in endpoints.values())
    if has_ephemeral:
        notes.append("Ephemeral URLs (TryCloudflare / localhost.run) change on every restart. Use Cloudflare Named Tunnel or an Ngrok static domain for a permanent URL.")
    if has_named_cf and not CF_CUSTOM_DOMAIN.strip():
        notes.append(f"In the Cloudflare Zero Trust Dashboard, point your Public Hostname origin to http://127.0.0.1:{primary_port}.")
    if has_cf:
        notes.append("Cloudflare / TryCloudflare tunnels enforce an idle read timeout (about 100s) on non-streaming requests during long <think> reasoning chains. Enable stream: true in coding agents, IDEs, and OpenAI SDK clients to avoid 524/499 disconnects.")

    sections = [("Overview", overview), ("Public Endpoints", endpoint_rows)]
    code_blocks = []

    if plan["expose_api"]:
        api_url = _first_url(api_endpoints)
        raw_key = api_keys[0] if api_keys else "ollama"
        shown_key = format_api_key_for_output(raw_key, mask_output=MASK_API_KEY_IN_OUTPUT)
        client_rows = [
            ("Provider / Adapter", "OpenAI Compatible"),
            ("Base URL (OpenAI)", f"{api_url}/v1"),
            ("Native Ollama URL", api_url),
            ("API Key", shown_key),
            ("API key source", key_source),
            ("Default model", active_model),
            ("Thinking mode", thinking_mode)
        ]
        if len(api_keys) > 1:
            extra_keys = [format_api_key_for_output(k, mask_output=MASK_API_KEY_IN_OUTPUT) for k in api_keys[1:]]
            client_rows.append(("Additional API keys", ", ".join(extra_keys)))
        if MASK_API_KEY_IN_OUTPUT:
            key_loc = "Custom keys from Cell 2 form" if CUSTOM_API_KEYS.strip() else str(base_dir / "security" / "gateway_api_keys.json")
            client_rows.append(("Full API keys file", key_loc))
            notes.append(f"MASK_API_KEY_IN_OUTPUT is enabled. Retrieve your full API key from: {key_loc}")
        elif api_keys:
            notes.append("API keys are displayed in full. Do not paste raw keys into public logs, screenshots, or GitHub issues (enable MASK_API_KEY_IN_OUTPUT for demos).")

        rpm_label = f"{int(RATE_LIMIT_RPM)} req/min per key" if int(RATE_LIMIT_RPM) > 0 else "Unlimited"
        security_rows = [
            ("API key auth", ("ENABLED", "ok") if api_keys else ("DISABLED", "fail")),
            ("Rate limit", (rpm_label, "ok" if int(RATE_LIMIT_RPM) > 0 else "info")),
            ("Thinking pass-through", thinking_mode),
            ("Accepted headers", "Authorization: Bearer <key>  |  X-API-Key: <key>" if api_keys else "-"),
            ("Access log & metrics", str(logs_dir / "gateway_usage.json"))
        ]
        sections.extend([("API Client Configuration", client_rows), ("Security & Rate Limiting", security_rows)])
        notes.append("Context length and parameters follow Cell 1 (native sampling by default unless Custom mode is active). Enable stream: true in clients; run Cell 3 for benchmarking and categorized gateway error metrics.")
        code_blocks = build_client_snippets(api_url, raw_key, active_model, mask_key=MASK_API_KEY_IN_OUTPUT)

    if plan["webui"] == "openwebui":
        webui_url = _first_url(webui_endpoints)
        ow_access = [
            ("Web UI URL", webui_url),
            ("Interface", webui_extra["title"]),
            ("Backend route", f"{GATEWAY_API}/v1 (THINKING_MODE enforced)"),
            ("Public signup", ("OPEN", "warn") if ALLOW_PUBLIC_REGISTRATION else ("ADMIN-FIRST / CLOSED", "ok")),
            ("Thinking UI", "Native collapsible <think> reasoning bubbles")
        ]
        ow_storage = [
            ("Google Drive folder", webui_extra["data_dir"]),
            ("SQLite backup", f"{webui_extra['db_archive']} (2-generation rotation)"),
            ("Sync interval", f"{SYNC_INTERVAL_SEC} seconds")
        ]
        sections.extend([("Open WebUI Access", ow_access), ("Open WebUI Persistence", ow_storage)])
        notes.append("On first visit to Open WebUI, register the initial Admin account. Subsequent signups are blocked unless ALLOW_PUBLIC_REGISTRATION is enabled.")

    if plan["webui"] == "librechat":
        webui_url = _first_url(webui_endpoints)
        creds = webui_extra["creds"]
        access_rows = [
            ("Web UI URL", webui_url),
            ("Login email", creds["email"]),
            ("Password", creds["password"]),
            ("Password source", webui_extra["password_source"]),
            ("Public registration", ("OPEN", "warn") if ALLOW_PUBLIC_REGISTRATION else ("CLOSED", "ok")),
            ("Backend route", f"{GATEWAY_API}/v1/ (THINKING_MODE enforced)"),
            ("LibreChat version", webui_extra["version"])
        ]
        storage_rows = [
            ("Markdown export", webui_extra["md_dir"] if AUTO_EXPORT_LIBRECHAT_MD else "Disabled"),
            ("JSON history", webui_extra["json_dir"] if AUTO_EXPORT_LIBRECHAT_MD else "Disabled"),
            ("Database backup", f"{webui_extra['db_archive']} (2-generation rotation)"),
            ("Sync interval", f"{SYNC_INTERVAL_SEC} seconds")
        ]
        sections.extend([("LibreChat Access", access_rows), ("LibreChat Persistence", storage_rows)])
        notes.append("Admin credentials are stored in Drive: librechat_data/admin_credentials.json. Run Cell 3 for service telemetry and benchmarking.")

    render_report(plan["title"], f"Online since {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", sections, notes, code_blocks)


try:
    run_service_launcher()
except RuntimeSetupError as err:
    render_report(
        err.title,
        "Cell 2 execution stopped due to a configuration or service error",
        [("Error Details", [("Status", ("FAILED", "fail")), ("Message", err.detail)])],
        notes=err.actions or ["Review Cell 2 form settings and run again."]
    )
