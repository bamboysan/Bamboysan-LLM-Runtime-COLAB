#@title Cell 1 - Ollama Engine & Model Manager { display-mode: "form" }
#@markdown **Bamboysan LLM Runtime COLAB** | Ollama server installation and optimization, native or custom inference parameters (`Model Default (Native)` / `Custom (Manual)`), `THINKING_MODE` control, GPU offload, hybrid-aware `Auto (Fit VRAM)` context sizing, VRAM preloading, anti-disconnect runtime protection, and model download management. This cell does not launch tunnels or a Web UI; continue to Cell 2 when finished.

#@markdown ---
#@markdown ### 1. Google Drive Storage
#@markdown Primary workspace directory for logs, state, credentials, LibreChat data, and chat exports. Keep `STORE_MODELS_IN_DRIVE` disabled to store model weights on Colab's fast local NVMe disk.
DRIVE_WORKSPACE = "/content/drive/MyDrive/AI_LLM_Workspace" #@param {type:"string"}
STORE_MODELS_IN_DRIVE = False #@param {type:"boolean"}

#@markdown ---
#@markdown ### 2. Server, VRAM & Compute Optimization
#@markdown - `FLASH_ATTENTION`: Accelerates attention computation and reduces VRAM consumption on long contexts (automatically enabled when `KV_CACHE_TYPE` is `q8_0` or `q4_0`).
#@markdown - `KV_CACHE_TYPE`: `q8_0` (recommended) cuts KV cache VRAM by about 50% with stable quality; `f16` full precision; `q4_0` maximum memory savings (about 75%).
#@markdown - `KEEP_ALIVE_DURATION`: How long loaded models remain in VRAM while idle; `-1` keeps them resident indefinitely.
#@markdown - `DEFAULT_CONTEXT_LENGTH`: `Auto (Fit VRAM)` (recommended) picks the largest safe context tier for your GPU VRAM (hybrid-attention aware, avoiding excessive KV allocation on CPU-offloaded models); `Default` uses each model's full native context length without artificial limits; or select/enter a fixed integer token cap.
#@markdown - `NUM_PARALLEL_REQUESTS` & `MAX_LOADED_MODELS`: Concurrent request slots per model and maximum simultaneously loaded models. KV cache memory scales with context x parallel slots.
#@markdown - `PRELOAD_MODEL_TO_VRAM`: Warms up the active model into VRAM at the end of Cell 1 so the first request responds immediately without cold-start latency.
FLASH_ATTENTION = True #@param {type:"boolean"}
KV_CACHE_TYPE = "q8_0" #@param ["q8_0", "f16", "q4_0"]
KEEP_ALIVE_DURATION = "-1" #@param ["5m", "15m", "30m", "1h", "-1"]
DEFAULT_CONTEXT_LENGTH = "Auto (Fit VRAM)" #@param ["Auto (Fit VRAM)", "Default", "4096", "8192", "16384", "32768", "65536", "131072", "262144"] {allow-input: true}
NUM_PARALLEL_REQUESTS = 1 #@param {type:"slider", min:1, max:8, step:1}
MAX_LOADED_MODELS = 1 #@param {type:"slider", min:1, max:4, step:1}
PRELOAD_MODEL_TO_VRAM = True #@param {type:"boolean"}

#@markdown ---
#@markdown ### 3. Inference Parameters, Thinking Mode & GPU Offload (Modelfile)
#@markdown - `APPLY_INFERENCE_PARAMETERS`: Embeds runtime parameters (context length, GPU offload, batch size, threads, max output tokens, and optional system prompt) into each model's Modelfile.
#@markdown - `APPLY_TO_INSTALLED_MODELS`: Re-applies updated parameters to all already installed models without re-downloading weights.
#@markdown - `PARAMETER_MODE`:
#@markdown   - `Model Default (Native)` (recommended): Does NOT inject or overwrite sampling parameters (`temperature`, `top_p`, `top_k`, `min_p`, penalties), letting modern reasoning/chat models use their own native defaults and honoring per-request client overrides. Switching back from `Custom (Manual)` cleanly strips previous sampling overrides while preserving `TEMPLATE` and `ADAPTER`.
#@markdown   - `Custom (Manual)`: Injects all manual sampling sliders/inputs below into each model's Modelfile.
#@markdown - `THINKING_MODE`: Default reasoning behavior enforced by Cell 2's API Gateway when clients do not explicitly specify `think`, `reasoning_effort`, or `chat_template_kwargs.enable_thinking`.
#@markdown - `GPU_OFFLOAD_LAYERS` (`num_gpu`), `BATCH_SIZE` (`num_batch`), `MAX_OUTPUT_TOKENS` (`num_predict`), and `SYSTEM_PROMPT` apply in both modes.
APPLY_INFERENCE_PARAMETERS = True #@param {type:"boolean"}
APPLY_TO_INSTALLED_MODELS = True #@param {type:"boolean"}
PARAMETER_MODE = "Model Default (Native)" #@param ["Model Default (Native)", "Custom (Manual)"]
THINKING_MODE = "Auto (Model Default)" #@param ["Auto (Model Default)", "Thinking ON (Full Reasoning)", "Thinking OFF (Fast Direct)"]
GPU_OFFLOAD_LAYERS = -1 #@param {type:"integer"}
BATCH_SIZE = "2048" #@param ["64", "128", "256", "512", "1024", "2048"]
MAX_OUTPUT_TOKENS = "-1" #@param ["-1", "512", "1024", "2048", "4096", "8192", "16384"] {allow-input: true}
TEMPERATURE = 0.7 #@param {type:"slider", min:0.0, max:2.0, step:0.05}
TOP_P = 0.9 #@param {type:"slider", min:0.0, max:1.0, step:0.01}
TOP_K = 40 #@param {type:"slider", min:1, max:200, step:1}
MIN_P = 0.0 #@param {type:"slider", min:0.0, max:1.0, step:0.01}
REPEAT_PENALTY = 1.0 #@param {type:"slider", min:1.0, max:2.0, step:0.01}
REPEAT_LAST_N = "64" #@param ["-1", "0", "64", "128", "256", "512", "1024", "2048"] {allow-input: true}
PRESENCE_PENALTY = 0.0 #@param {type:"slider", min:0.0, max:2.0, step:0.05}
FREQUENCY_PENALTY = 0.0 #@param {type:"slider", min:0.0, max:2.0, step:0.05}
SYSTEM_PROMPT = "" #@param {type:"string"}

#@markdown ---
#@markdown ### 4. Anti-Disconnect Runtime Protection
#@markdown Prevents Colab browser idle disconnects with zero GPU overhead.
ENABLE_ANTI_DISCONNECT = True #@param {type:"boolean"}
HEARTBEAT_INTERVAL_SEC = 60 #@param {type:"slider", min:30, max:180, step:30}

#@markdown ---
#@markdown ### 5. Download Models
#@markdown - `HF_TOKEN_INPUT`: Optional for gated/private Hugging Face repositories. Leave blank to automatically read Colab Secrets `HF_TOKEN` (recommended so tokens are never saved inside the notebook).
#@markdown - `DOWNLOAD_MODELS`: Supports Ollama registry tags (`model:tag`, `user/model:tag`), `ollama pull ...` commands, `ollama.com` URLs, Hugging Face single-file GGUF, multi-file sharded GGUF (auto-downloads all shards & merges), and Safetensors repositories (`https://huggingface.co/user/repo`, `hf.co/user/repo:UD-Q4_K_M`, `/tree/main/<quant>` subfolder URLs), direct `.gguf`/`.safetensors` URLs (`/resolve/` or `/blob/`), external `.gguf` URLs, and local/Drive `.gguf` files or Safetensors folders. Separate multiple entries with commas. Models already installed in Ollama are automatically skipped without re-downloading when Cell 1 is re-run.
#@markdown - Quantization automatically matches the model you specify: GGUF repos follow the linked tag or repo default (ignoring LoRA/mmproj auxiliary files), and Safetensors repos import native weights as-is unless you append a quantization suffix (such as `:Q4_K_M` or `:Q8_0`).
#@markdown - `MODEL_ALIAS`: Optional custom Ollama tag alias (applies only when downloading a single model).
#@markdown - `INSPECT_HF_QUANTIZATIONS`: When enabled, lists all available quantizations in the Hugging Face repository entered in `DOWNLOAD_MODELS` along with file/shard count, size (GB), and GPU VRAM fit estimate without downloading.
#@markdown - `INCLUDE_MMPROJ_VISION`: When enabled, also downloads and attaches any `mmproj*.gguf` vision projector file found in the Hugging Face repo (disabled by default to save disk and VRAM).
#@markdown - `INCLUDE_LORA_ADAPTER`: When enabled, also downloads and attaches any GGUF LoRA adapter (`*-lora-*.gguf`) found in the Hugging Face repo via Modelfile `ADAPTER` (disabled by default).
HF_TOKEN_INPUT = "" #@param {type:"string"}
DOWNLOAD_MODELS = "" #@param {type:"string"}
MODEL_ALIAS = "" #@param {type:"string"}
INSPECT_HF_QUANTIZATIONS = False #@param {type:"boolean"}
INCLUDE_MMPROJ_VISION = False #@param {type:"boolean"}
INCLUDE_LORA_ADAPTER = False #@param {type:"boolean"}

#@markdown ---
#@markdown ### 6. Disk Maintenance (Optional)
#@markdown Comma-separated list of installed Ollama model tags to remove to reclaim disk space.
REMOVE_OLLAMA_MODELS = "" #@param {type:"string"}

import gc
import os
import re
import sys
import glob
import json
import time
import shutil
import hashlib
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
TEMP_CACHE_DIR = Path("/content/temp_gguf_cache")
LOCAL_LOG_DIR = Path("/content/runtime_logs")
LLAMA_TOOLS_DIR = Path("/content/llama_tools")
TOTAL_STEPS = 5

RUNTIME_PARAM_KEYS = ("num_ctx", "num_gpu", "num_batch", "num_thread", "num_predict")
SAMPLING_PARAM_KEYS = (
    "temperature", "top_p", "top_k", "min_p",
    "repeat_penalty", "repeat_last_n", "presence_penalty", "frequency_penalty"
)
MANAGED_PARAM_KEYS = RUNTIME_PARAM_KEYS + SAMPLING_PARAM_KEYS
AUTO_CONTEXT_TIERS = (4096, 8192, 16384, 32768, 65536, 131072, 262144)
VALID_THINKING_MODES = (
    "Auto (Model Default)",
    "Thinking ON (Full Reasoning)",
    "Thinking OFF (Fast Direct)"
)
REPO_DEFAULT_QUANT_ORDER = ("Q4_K_M", "Q4_K_S", "Q4_0", "IQ4_XS", "Q5_K_M", "Q5_K_S", "Q6_K", "Q8_0")
OLLAMA_QUANTIZE_MAP = {
    "q2_k": "q2_K", "q3_k_s": "q3_K_S", "q3_k_m": "q3_K_M", "q3_k_l": "q3_K_L",
    "q4_0": "q4_0", "q4_1": "q4_1", "q4_k_s": "q4_K_S", "q4_k_m": "q4_K_M",
    "q5_0": "q5_0", "q5_1": "q5_1", "q5_k_s": "q5_K_S", "q5_k_m": "q5_K_M",
    "q6_k": "q6_K", "q8_0": "q8_0", "f16": "f16", "fp16": "f16", "bf16": "bf16", "f32": "f32"
}
SAFETENSORS_ALLOWED_EXTS = (".safetensors", ".json", ".model", ".tiktoken", ".jinja")
SAFETENSORS_EXTRA_FILES = {"merges.txt", "vocab.txt", "tokenizer.txt"}
KV_BYTES_PER_ELEM = {"f16": 2.0, "q8_0": 1.0625, "q4_0": 0.5625}
QUANT_REGEX = re.compile(
    r"(?<![A-Za-z0-9])((?:UD-)?(?:I?Q|TQ)\d+(?:_[A-Za-z0-9]+)*|MXFP4(?:_MOE)?|BF16|F16|FP16|F32)(?![A-Za-z0-9])",
    re.IGNORECASE
)
NON_BASE_GGUF_REGEX = re.compile(
    r"(?:^|[-_./])(mmproj|lora|adapter|projector|draft)(?:[-_./]|$)",
    re.IGNORECASE
)
SHARD_REGEX = re.compile(r"-(\d{5})-of-(\d{5})\.gguf$", re.IGNORECASE)
MODELFILE_HEADER_PREFIXES = ("# Modelfile generated by", "# To build a new Modelfile", "# FROM ")
NON_TEXT_CTX_MARKERS = ("vision", "audio", "clip", "projector", "mmproj", "encoder")


class RuntimeSetupError(Exception):
    """Structured operational error with actionable troubleshooting guidance."""
    def __init__(self, title, detail, actions=None):
        super().__init__(f"{title}: {detail}")
        self.title = title
        self.detail = detail
        self.actions = actions or []


# ----------------------------------------------------------------------------
# Plain-text report utilities (icon-free, native Colab theme)
# ----------------------------------------------------------------------------
def log_step(index, title):
    print(f"\n[{index}/{TOTAL_STEPS}] {title}", flush=True)
    print("-" * 78, flush=True)


def log(level, message):
    print(f"  {('[' + level + ']'):<8}{message}", flush=True)


def fmt_bytes(num):
    num = float(num or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if num < 1024 or unit == "TB":
            return f"{int(num)} B" if unit == "B" else f"{num:.2f} {unit}"
        num /= 1024


def fmt_ctx(value):
    return f"{int(value):,}" if value else "-"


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


# ----------------------------------------------------------------------------
# Configuration validation & Parameter Mode
# ----------------------------------------------------------------------------
def parse_int(value, name):
    raw = str(value).strip()
    if re.fullmatch(r"-?\d+\.0+", raw):
        raw = raw.split(".", 1)[0]
    try:
        return int(raw.replace(".", "").replace(",", ""))
    except ValueError:
        raise RuntimeSetupError(
            f"Invalid {name} Configuration",
            f"Value could not be parsed as an integer: {value!r}",
            [f"Review the {name} input in Cell 1 and re-run."]
        )


def resolve_fixed_context():
    """'auto' = Auto (Fit VRAM); None = Default model-native context; int = fixed context cap."""
    raw = str(DEFAULT_CONTEXT_LENGTH).strip()
    low = raw.lower()
    if low.startswith("auto"):
        return "auto"
    if not raw or low.startswith(("default", "native", "unlimited")):
        return None
    value = parse_int(raw, "DEFAULT_CONTEXT_LENGTH")
    if value < 512:
        raise RuntimeSetupError(
            "Context Length Too Small",
            f"DEFAULT_CONTEXT_LENGTH is set to {value}; minimum allowed is 512 tokens.",
            ["Select 'Auto (Fit VRAM)', 'Default', or enter an integer >= 512 for DEFAULT_CONTEXT_LENGTH."]
        )
    return value


def resolve_thinking_mode():
    mode = str(THINKING_MODE).strip()
    return mode if mode in VALID_THINKING_MODES else "Auto (Model Default)"


def detect_physical_cpu_cores():
    """Detects physical CPU core count to avoid hyperthread memory-bandwidth contention during hybrid offload."""
    logical = os.cpu_count() or 2
    try:
        pairs = set()
        phys_id, core_id = None, None
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8", errors="ignore").splitlines():
            if not line.strip():
                if phys_id is not None and core_id is not None:
                    pairs.add((phys_id, core_id))
                phys_id, core_id = None, None
            elif ":" in line:
                k, v = [p.strip() for p in line.split(":", 1)]
                if k == "physical id":
                    phys_id = v
                elif k == "core id":
                    core_id = v
        if phys_id is not None and core_id is not None:
            pairs.add((phys_id, core_id))
        if len(pairs) > 1:
            return len(pairs)
    except Exception:
        pass
    return max(1, logical // 2) if logical >= 2 else 1


def ensure_pip_packages(packages, optional=False):
    missing = [pkg for mod, pkg in packages if importlib.util.find_spec(mod) is None]
    if not missing:
        return
    cmd = [sys.executable, "-m", "pip", "install", "-q", *missing]
    if optional:
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    else:
        subprocess.run(cmd, check=True)


def get_base_params():
    max_output = parse_int(MAX_OUTPUT_TOKENS, "MAX_OUTPUT_TOKENS")
    if max_output == 0 or max_output < -1:
        raise RuntimeSetupError(
            "Invalid MAX_OUTPUT_TOKENS Value",
            f"MAX_OUTPUT_TOKENS was set to {max_output}.",
            ["Use -1 (unlimited) or a positive integer (e.g. 2048 or 4096)."]
        )

    runtime_params = {
        "num_gpu": int(GPU_OFFLOAD_LAYERS),
        "num_batch": int(BATCH_SIZE),
        "num_thread": detect_physical_cpu_cores(),
        "num_predict": max_output
    }

    mode_raw = str(PARAMETER_MODE).strip()
    if mode_raw == "Custom (Manual)" or mode_raw.lower().startswith("custom"):
        mode_name = "Custom (Manual)"
        repeat_last_n = parse_int(REPEAT_LAST_N, "REPEAT_LAST_N")
        if repeat_last_n < -1:
            raise RuntimeSetupError(
                "Invalid REPEAT_LAST_N Value",
                f"REPEAT_LAST_N was set to {repeat_last_n}.",
                ["Use -1 (full context), 0 (disabled), or a positive integer (e.g. 64)."]
            )
        sampling = {
            "temperature": round(float(TEMPERATURE), 4),
            "top_p": round(float(TOP_P), 4),
            "top_k": int(TOP_K),
            "min_p": round(float(MIN_P), 4),
            "repeat_penalty": round(float(REPEAT_PENALTY), 4),
            "repeat_last_n": repeat_last_n,
            "presence_penalty": round(float(PRESENCE_PENALTY), 4),
            "frequency_penalty": round(float(FREQUENCY_PENALTY), 4)
        }
        return {**runtime_params, **sampling}, mode_name

    return runtime_params, "Model Default (Native)"


def read_secret_or_input(direct_value, secret_name):
    value = (direct_value or "").strip()
    if value:
        return value
    try:
        from google.colab import userdata
        secret_val = userdata.get(secret_name)
        return secret_val.strip() if secret_val else None
    except Exception:
        return os.environ.get(secret_name) or None


def sanitize_ollama_name(raw_name, tag="latest"):
    if ":" in raw_name and tag == "latest":
        raw_name, tag = raw_name.rsplit(":", 1)
    base = raw_name.lower().replace(".gguf", "")
    base = re.sub(r"[^a-z0-9._/-]", "-", base)
    base = re.sub(r"-{2,}", "-", base).strip("-._/")
    base = base.split("/")[-1] or "custom-model"
    if len(base) > 48:
        short_hash = hashlib.md5(raw_name.encode("utf-8")).hexdigest()[:4]
        base = f"{base[:42].rstrip('-._')}-{short_hash}"
    clean_tag = re.sub(r"[^a-z0-9._-]", "-", (tag or "latest").lower())
    clean_tag = re.sub(r"-{2,}", "-", clean_tag).strip("-._")[:32] or "latest"
    return f"{base}:{clean_tag}"


def normalize_tag(tag):
    """Normalizes tag format to match /api/tags (appending ':latest' when untagged)."""
    return tag if ":" in tag.split("/")[-1] else f"{tag}:latest"


def normalize_source_key(raw):
    """Normalizes a model source string so source -> Ollama tag mappings remain consistent across runs."""
    s = str(raw or "").strip().strip('"').strip("'")
    s = re.sub(r"^ollama\s+(?:pull|run)\s+", "", s, flags=re.IGNORECASE).strip()
    return s.rstrip("/")


def match_installed_tag(candidate, installed_names):
    """Returns the installed Ollama tag matching candidate (exact or case-insensitive) if already present."""
    if not candidate or not installed_names:
        return None
    norm = normalize_tag(str(candidate).strip())
    for name in installed_names:
        if normalize_tag(name) == norm:
            return name
    norm_low = norm.lower()
    for name in installed_names:
        if normalize_tag(name).lower() == norm_low:
            return name
    return None


def load_source_tag_map(dirs):
    """Loads persisted source -> Ollama tag mappings from Drive logs and local state."""
    mapping = {}
    candidates = [dirs["logs"] / "installed_models.json", STATE_FILE] if dirs else [STATE_FILE]
    for path in candidates:
        if path.exists():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                raw_map = data.get("source_tag_map")
                if isinstance(raw_map, dict):
                    for k, v in raw_map.items():
                        nk = normalize_source_key(k)
                        if nk and v:
                            mapping[nk] = str(v)
                for item in (data.get("session_downloaded") or []) + (data.get("session_reused") or []):
                    if isinstance(item, dict) and item.get("source") and item.get("ollama_tag"):
                        nk = normalize_source_key(item["source"])
                        if nk:
                            mapping[nk] = str(item["ollama_tag"])
            except Exception:
                pass
    return mapping


def extract_quant(filename):
    match = QUANT_REGEX.search(Path(filename).name)
    return match.group(1).upper() if match else None


def free_disk_bytes(path=None):
    target = Path(path) if path is not None else Path(os.environ.get("OLLAMA_MODELS", "/root/.ollama/models"))
    target.mkdir(parents=True, exist_ok=True)
    return shutil.disk_usage(target).free


def get_temp_cache_dir():
    TEMP_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    return TEMP_CACHE_DIR


def strip_system_directives(lines):
    """Removes existing SYSTEM directives (single-line or multiline triple-quoted) from a Modelfile."""
    result = []
    in_triple = False
    for line in lines:
        if in_triple:
            if '"""' in line:
                in_triple = False
            continue
        if re.match(r"^\s*SYSTEM\s+", line, re.IGNORECASE):
            after = re.sub(r"^\s*SYSTEM\s+", "", line, count=1, flags=re.IGNORECASE)
            if after.startswith('"""'):
                rest = after[3:]
                if '"""' not in rest:
                    in_triple = True
            continue
        result.append(line)
    return result


def format_system_directive(prompt_text):
    clean = prompt_text.strip().replace('"""', '\\"\\"\\"')
    return f'SYSTEM """\n{clean}\n"""'


# ----------------------------------------------------------------------------
# Ollama API & VRAM fit analysis
# ----------------------------------------------------------------------------
def ollama_request(path, payload=None, method=None, timeout=15):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        OLLAMA_API + path,
        data=data,
        headers={"Content-Type": "application/json"},
        method=method or ("POST" if data is not None else "GET")
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = resp.read().decode("utf-8")
        return json.loads(body) if body.strip() else {}


def ollama_alive():
    try:
        with urllib.request.urlopen(OLLAMA_API, timeout=3) as resp:
            return resp.status == 200
    except Exception:
        return False


def fetch_installed_models():
    try:
        return ollama_request("/api/tags", timeout=10).get("models", [])
    except Exception:
        return []


def installed_model_names():
    return [m.get("name") or m.get("model") for m in fetch_installed_models()]


def show_model(tag):
    try:
        return ollama_request("/api/show", {"model": tag, "name": tag}, timeout=60)
    except Exception:
        return {}


def fetch_running_models():
    try:
        return ollama_request("/api/ps", timeout=5).get("models", [])
    except Exception:
        return []


def native_context_from_show(info):
    """Reads the primary text model's native context length (ignoring vision/audio encoders)."""
    model_info = info.get("model_info") or {}
    arch = model_info.get("general.architecture")
    if isinstance(arch, str) and arch:
        primary = model_info.get(f"{arch}.context_length")
        if isinstance(primary, (int, float)) and primary > 0:
            return int(primary)

    candidates = []
    for key, value in model_info.items():
        lower = key.lower()
        if lower.endswith(".context_length") and isinstance(value, (int, float)) and value > 0:
            if not any(marker in lower for marker in NON_TEXT_CTX_MARKERS):
                candidates.append(int(value))
    return max(candidates) if candidates else None


def current_num_ctx_from_show(info):
    match = re.search(r"^\s*num_ctx\s+(\d+)", info.get("parameters") or "", re.MULTILINE)
    return int(match.group(1)) if match else None


def parse_show_parameters(param_text):
    """Parses the /api/show 'parameters' block into a lowercase key -> last value dict."""
    parsed = {}
    for line in (param_text or "").splitlines():
        parts = line.strip().split(None, 1)
        if len(parts) == 2:
            parsed[parts[0].lower()] = parts[1].strip()
    return parsed


def parameters_already_match(info, target_params, system_prompt="", expect_num_ctx=True, strip_sampling=False, strip_system=False):
    """Returns True when all target parameters (and optional system prompt) already match the installed model."""
    if not info:
        return False
    current = parse_show_parameters(info.get("parameters") or "")
    if not expect_num_ctx and "num_ctx" in current:
        return False
    if strip_sampling:
        for skey in SAMPLING_PARAM_KEYS:
            if skey in current and skey not in target_params:
                return False
    for key, expected in target_params.items():
        cur_val = current.get(key.lower())
        if cur_val is None:
            return False
        try:
            if abs(float(cur_val) - float(expected)) > 1e-6:
                return False
        except (TypeError, ValueError):
            if str(cur_val).strip() != str(expected).strip():
                return False
    if (system_prompt or "").strip():
        if (info.get("system") or "").strip() != system_prompt.strip():
            return False
    elif strip_system and (info.get("system") or "").strip():
        return False
    return True


def estimate_kv_cache_bytes(info, effective_ctx, kv_type, parallel):
    """
    Estimates KV cache footprint from GGUF architecture metadata.
    Supports uniform full attention, per-layer head_count_kv lists (with 0 for linear/SSM layers),
    full_attention_interval hybrid architectures, and sliding-window attention.
    Returns (kv_bytes, per_token_bytes, attention_meta).
    """
    model_info = (info or {}).get("model_info") or {}
    arch = model_info.get("general.architecture")
    elem_bytes = KV_BYTES_PER_ELEM.get(kv_type, 2.0)
    eff_ctx = max(1, int(effective_ctx or 1))
    par = max(1, int(parallel or 1))

    if not (isinstance(arch, str) and arch):
        return None, None, {"hybrid": False, "kind": "unknown"}

    layers = model_info.get(f"{arch}.block_count")
    raw_kv_heads = model_info.get(f"{arch}.attention.head_count_kv")
    if raw_kv_heads is None:
        raw_kv_heads = model_info.get(f"{arch}.attention.head_count")

    key_len = model_info.get(f"{arch}.attention.key_length")
    val_len = model_info.get(f"{arch}.attention.value_length")
    emb = model_info.get(f"{arch}.embedding_length")
    if isinstance(key_len, (int, float)) and key_len > 0 and isinstance(val_len, (int, float)) and val_len > 0:
        kv_dim_sum = float(key_len) + float(val_len)
    elif isinstance(val_len, (int, float)) and val_len > 0:
        kv_dim_sum = 2.0 * float(val_len)
    elif isinstance(key_len, (int, float)) and key_len > 0:
        kv_dim_sum = 2.0 * float(key_len)
    else:
        raw_heads = model_info.get(f"{arch}.attention.head_count")
        if isinstance(raw_heads, list):
            pos_heads = [h for h in raw_heads if isinstance(h, (int, float)) and h > 0]
            heads = max(pos_heads) if pos_heads else 0
        else:
            heads = raw_heads
        if isinstance(emb, (int, float)) and isinstance(heads, (int, float)) and heads > 0:
            kv_dim_sum = 2.0 * float(int(emb // heads))
        else:
            kv_dim_sum = 0.0

    if kv_dim_sum <= 0:
        return None, None, {"hybrid": False, "kind": "unknown"}

    if isinstance(emb, (int, float)) and emb > 0:
        linear_state_per_layer = min(16 * 1024 * 1024, max(2 * 1024 * 1024, int(float(emb) * 1024)))
    else:
        linear_state_per_layer = 4 * 1024 * 1024

    full_interval = model_info.get(f"{arch}.full_attention_interval")
    if not (isinstance(full_interval, (int, float)) and full_interval > 1):
        full_interval = model_info.get(f"{arch}.attention.full_attention_interval")
    full_interval = int(full_interval) if isinstance(full_interval, (int, float)) and full_interval > 1 else None

    sliding_window = model_info.get(f"{arch}.attention.sliding_window")
    sliding_window = int(sliding_window) if isinstance(sliding_window, (int, float)) and sliding_window > 0 else None

    sliding_pattern = model_info.get(f"{arch}.attention.sliding_window_pattern")
    sliding_pattern = int(sliding_pattern) if isinstance(sliding_pattern, (int, float)) and sliding_pattern > 1 else None

    # Case 1: Per-layer head_count_kv array (e.g. 0 marks linear/SSM/DeltaNet layers)
    if isinstance(raw_kv_heads, list) and len(raw_kv_heads) > 0:
        total_layers = len(raw_kv_heads)
        active_indices = [
            (idx, float(h)) for idx, h in enumerate(raw_kv_heads)
            if isinstance(h, (int, float)) and h > 0
        ]
        linear_layers = total_layers - len(active_indices)
        fixed_state = linear_layers * linear_state_per_layer * par

        if sliding_window and (sliding_pattern or full_interval):
            pat = sliding_pattern or full_interval
            full_heads_sum = 0.0
            sliding_heads_sum = 0.0
            full_cnt = 0
            sliding_cnt = 0
            for idx, h in active_indices:
                if (idx + 1) % pat == 0:
                    full_heads_sum += h
                    full_cnt += 1
                else:
                    sliding_heads_sum += h
                    sliding_cnt += 1
            if full_cnt == 0 and active_indices:
                full_heads_sum = active_indices[-1][1]
                sliding_heads_sum = max(0.0, sliding_heads_sum - full_heads_sum)
                full_cnt = 1
                sliding_cnt = max(0, sliding_cnt - 1)
            full_per_tok = full_heads_sum * kv_dim_sum * elem_bytes
            slide_per_tok = sliding_heads_sum * kv_dim_sum * elem_bytes
            slide_ctx = min(eff_ctx, sliding_window)
            kv_bytes = int((full_per_tok * eff_ctx + slide_per_tok * slide_ctx) * par) + fixed_state
            per_token = full_per_tok + (slide_per_tok if eff_ctx <= slide_ctx else 0.0)
            return kv_bytes, per_token, {
                "hybrid": True,
                "kind": "per_layer_sliding_hybrid",
                "total_layers": total_layers,
                "full_attn_layers": full_cnt,
                "linear_layers": linear_layers,
                "sliding_layers": sliding_cnt,
                "sliding_window": sliding_window,
                "fixed_state_bytes": fixed_state
            }

        if sliding_window and linear_layers == 0:
            slide_ctx = min(eff_ctx, sliding_window)
            per_tok = sum(h for _, h in active_indices) * kv_dim_sum * elem_bytes
            kv_bytes = int(per_tok * slide_ctx * par)
            return kv_bytes, (per_tok if eff_ctx <= slide_ctx else 0.0), {
                "hybrid": True,
                "kind": "sliding_window",
                "total_layers": total_layers,
                "full_attn_layers": 0,
                "linear_layers": 0,
                "sliding_layers": len(active_indices),
                "sliding_window": sliding_window,
                "fixed_state_bytes": 0
            }

        per_token = sum(h for _, h in active_indices) * kv_dim_sum * elem_bytes
        kv_bytes = int(per_token * eff_ctx * par) + fixed_state
        is_hybrid = linear_layers > 0
        return kv_bytes, per_token, {
            "hybrid": is_hybrid,
            "kind": "per_layer_hybrid" if is_hybrid else "uniform",
            "total_layers": total_layers,
            "full_attn_layers": len(active_indices),
            "linear_layers": linear_layers,
            "sliding_layers": 0,
            "fixed_state_bytes": fixed_state
        }

    # Scalar head_count_kv path
    if not (isinstance(layers, (int, float)) and layers > 0 and isinstance(raw_kv_heads, (int, float)) and raw_kv_heads > 0):
        return None, None, {"hybrid": False, "kind": "unknown"}

    total_layers = int(layers)
    kv_heads = float(raw_kv_heads)
    layer_per_tok = kv_heads * kv_dim_sum * elem_bytes

    # Case 2: Hybrid full_attention_interval or sliding_window_pattern
    if full_interval or (sliding_window and sliding_pattern):
        interval = full_interval or sliding_pattern
        full_layers = max(1, round(total_layers / float(interval)))
        other_layers = max(0, total_layers - full_layers)
        if sliding_window:
            slide_ctx = min(eff_ctx, sliding_window)
            full_per_tok = float(full_layers) * layer_per_tok
            slide_per_tok = float(other_layers) * layer_per_tok
            kv_bytes = int((full_per_tok * eff_ctx + slide_per_tok * slide_ctx) * par)
            per_token = full_per_tok + (slide_per_tok if eff_ctx <= slide_ctx else 0.0)
            return kv_bytes, per_token, {
                "hybrid": True,
                "kind": "sliding_hybrid",
                "total_layers": total_layers,
                "full_attn_layers": full_layers,
                "linear_layers": 0,
                "sliding_layers": other_layers,
                "sliding_window": sliding_window,
                "fixed_state_bytes": 0
            }
        per_token = float(full_layers) * layer_per_tok
        fixed_state = other_layers * linear_state_per_layer * par
        kv_bytes = int(per_token * eff_ctx * par) + fixed_state
        return kv_bytes, per_token, {
            "hybrid": True,
            "kind": "interval_hybrid",
            "total_layers": total_layers,
            "full_attn_layers": full_layers,
            "linear_layers": other_layers,
            "sliding_layers": 0,
            "full_attention_interval": interval,
            "fixed_state_bytes": fixed_state
        }

    # Case 3: Pure sliding-window attention
    if sliding_window:
        slide_ctx = min(eff_ctx, sliding_window)
        per_tok = float(total_layers) * layer_per_tok
        kv_bytes = int(per_tok * slide_ctx * par)
        return kv_bytes, (per_tok if eff_ctx <= slide_ctx else 0.0), {
            "hybrid": True,
            "kind": "sliding_window",
            "total_layers": total_layers,
            "full_attn_layers": 0,
            "linear_layers": 0,
            "sliding_layers": total_layers,
            "sliding_window": sliding_window,
            "fixed_state_bytes": 0
        }

    # Case 4: Standard uniform full attention
    per_token = float(total_layers) * layer_per_tok
    kv_bytes = int(per_token * eff_ctx * par)
    return kv_bytes, per_token, {
        "hybrid": False,
        "kind": "uniform",
        "total_layers": total_layers,
        "full_attn_layers": total_layers,
        "linear_layers": 0,
        "sliding_layers": 0,
        "fixed_state_bytes": 0
    }


def resolve_num_ctx(native_ctx, fixed_context, model_size=0, info=None, gpu_vram_bytes=0, kv_type=None, parallel=None):
    """
    Resolves target num_ctx for a model:
    - None ('Default'): full native context.
    - int: fixed context cap, clamped to native_ctx if known.
    - 'auto' ('Auto (Fit VRAM)'): picks largest tier fitting GPU VRAM budget, balanced 32K/16K on CPU offload, or <=16K on CPU-only.
    """
    if fixed_context is None:
        return native_ctx
    if isinstance(fixed_context, int):
        if native_ctx and fixed_context > native_ctx:
            return native_ctx
        return fixed_context

    # Auto (Fit VRAM)
    kv_t = kv_type or KV_CACHE_TYPE
    par = max(1, int(parallel or NUM_PARALLEL_REQUESTS))

    def _clamp(ctx_val):
        return min(int(ctx_val), int(native_ctx)) if native_ctx else int(ctx_val)

    def _est_kv(ctx_val):
        kv_b, _, _ = estimate_kv_cache_bytes(info or {}, ctx_val, kv_t, par)
        if kv_b is not None:
            return kv_b
        ratio = KV_BYTES_PER_ELEM.get(kv_t, 2.0) / 2.0
        return int(max(int(model_size or 0), 1) * 0.08 * (ctx_val / 8192.0) * ratio * par)

    if not gpu_vram_bytes or gpu_vram_bytes <= 0:
        return _clamp(16384)

    overhead = int(0.9 * (1024 ** 3))
    vram_budget = int(float(gpu_vram_bytes) * 0.90)
    weights = int(model_size or 0)
    remaining_vram = vram_budget - weights - overhead

    if remaining_vram > 0:
        tiers = sorted({
            _clamp(t) for t in AUTO_CONTEXT_TIERS
            if not native_ctx or t <= native_ctx
        })
        if native_ctx and (not tiers or (tiers[-1] < native_ctx and native_ctx < AUTO_CONTEXT_TIERS[-1])):
            tiers.append(int(native_ctx))
        if not tiers:
            tiers = [int(native_ctx)] if native_ctx else [8192]

        floor_ctx = _clamp(8192)
        chosen = None
        for tier in tiers:
            if _est_kv(tier) <= remaining_vram:
                chosen = tier
        if chosen is None or chosen < floor_ctx:
            return floor_ctx
        return chosen

    # Hybrid GPU + CPU offload: VRAM-proportional KV cap keeps KV compact on smaller GPUs (e.g. 15 GB T4)
    ctx_32k = _clamp(32768)
    hybrid_kv_cap = min(int(2.5 * (1024 ** 3)), int(float(gpu_vram_bytes) * 0.15))
    if _est_kv(ctx_32k) <= hybrid_kv_cap:
        return ctx_32k
    return _clamp(16384)


def analyze_vram_fit(model_size, info, num_ctx, native_ctx, gpu_vram_bytes, kv_type, parallel):
    """Evaluates estimated weights + KV cache footprint against detected GPU VRAM."""
    effective_ctx = num_ctx or native_ctx or 4096
    kv_bytes, per_token, attn_meta = estimate_kv_cache_bytes(info, effective_ctx, kv_type, parallel)
    method = "architecture"
    if kv_bytes is None:
        ratio = KV_BYTES_PER_ELEM.get(kv_type, 2.0) / 2.0
        kv_bytes = int(max(model_size, 1) * 0.08 * (effective_ctx / 8192.0) * ratio * max(1, int(parallel)))
        method = "heuristic"

    overhead = int(0.9 * (1024 ** 3))
    total_est = int(model_size) + kv_bytes + overhead
    base_result = {
        "weights_bytes": int(model_size),
        "kv_bytes": kv_bytes,
        "total_est_bytes": total_est,
        "method": method,
        "hybrid_attention": bool((attn_meta or {}).get("hybrid")),
        "attention_kind": (attn_meta or {}).get("kind", "unknown")
    }
    if not gpu_vram_bytes:
        return {
            **base_result,
            "status": "NO_GPU", "badge": ("CPU ONLY", "warn"),
            "recommendation": ""
        }

    usage_ratio = total_est / float(gpu_vram_bytes)
    if usage_ratio <= 0.90:
        status, badge, rec = "FIT", ("GPU FIT", "ok"), ""
    elif usage_ratio <= 1.05:
        status, badge = "TIGHT", ("TIGHT VRAM", "warn")
        rec = _build_vram_recommendation(model_size, info, effective_ctx, gpu_vram_bytes, kv_type, parallel, per_token)
    else:
        status, badge = "OVER_VRAM", ("CPU OFFLOAD", "fail")
        rec = _build_vram_recommendation(model_size, info, effective_ctx, gpu_vram_bytes, kv_type, parallel, per_token)

    return {
        **base_result,
        "status": status, "badge": badge,
        "usage_pct": round(usage_ratio * 100, 1),
        "recommendation": rec
    }


def _build_vram_recommendation(model_size, info, effective_ctx, gpu_vram_bytes, kv_type, parallel, per_token):
    overhead = int(0.9 * (1024 ** 3))
    free_for_kv = int(gpu_vram_bytes * 0.90) - int(model_size) - overhead
    if free_for_kv <= 0:
        return ""
    tips = []
    if kv_type == "f16":
        kv_q8, _, _ = estimate_kv_cache_bytes(info, effective_ctx, "q8_0", parallel)
        if kv_q8 is not None and kv_q8 <= free_for_kv:
            tips.append("switch KV_CACHE_TYPE to q8_0 to fit fully on GPU")
        else:
            tips.append("switch KV_CACHE_TYPE to q8_0 or q4_0")
    elif kv_type == "q8_0":
        tips.append("switch KV_CACHE_TYPE to q4_0")
    if per_token and per_token > 0:
        safe_ctx = int(free_for_kv // (per_token * max(1, int(parallel))))
        safe_ctx = (safe_ctx // 1024) * 1024
        if safe_ctx >= 2048 and safe_ctx < effective_ctx:
            tips.append(f"or cap DEFAULT_CONTEXT_LENGTH to around {fmt_ctx(safe_ctx)} tokens")
    return ("Recommendation: " + ", ".join(tips) + ".") if tips else ""


def build_parameter_lines(params):
    return "\n".join(f"PARAMETER {k} {v}" for k, v in params.items())


def pull_model(model_tag, quiet_fail=False):
    """Pulls a model via Ollama REST API with concise 10% layer progress updates."""
    log("PULL", model_tag)
    payload = json.dumps({"model": model_tag, "name": model_tag, "stream": True}).encode("utf-8")
    req = urllib.request.Request(
        OLLAMA_API + "/api/pull", data=payload,
        headers={"Content-Type": "application/json"}, method="POST"
    )
    progress, started, last_status, success = {}, {}, None, False
    fail_level = "INFO" if quiet_fail else "FAIL"
    try:
        with urllib.request.urlopen(req, timeout=3600) as resp:
            for raw in resp:
                line = raw.decode("utf-8", errors="ignore").strip()
                if not line:
                    continue
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if event.get("error"):
                    log(fail_level, event["error"])
                    return False
                status = event.get("status", "")
                digest, total, done = event.get("digest"), event.get("total"), event.get("completed") or 0
                if digest and total:
                    key = digest.replace("sha256:", "")[:12]
                    started.setdefault(key, time.time())
                    step = int(done * 100 / total) // 10 * 10
                    if step > progress.get(key, -1):
                        progress[key] = step
                        elapsed = max(time.time() - started[key], 0.001)
                        speed = done / elapsed / (1024 ** 2)
                        print(f"          layer {key}  {step:>3}%  {fmt_bytes(done):>11} / {fmt_bytes(total):<11} {speed:8.1f} MB/s", flush=True)
                elif status and status != last_status and not digest:
                    print(f"          {status}", flush=True)
                    last_status = status
                if status == "success":
                    success = True
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="ignore").strip()
        log(fail_level, f"HTTP {e.code}: {detail}")
        return False
    except Exception as e:
        log(fail_level, f"Pull failed: {e}")
        return False
    if not success:
        log(fail_level, "Pull ended without a success status.")
    return success


def copy_model(source_tag, alias):
    target = sanitize_ollama_name(alias)
    if target == normalize_tag(source_tag):
        return target
    res = subprocess.run(["ollama", "cp", source_tag, target], capture_output=True, text=True)
    if res.returncode == 0:
        log("OK", f"Alias created: {target} (shares weights with {source_tag})")
        return target
    log("WARN", f"Failed to create alias '{target}': {(res.stderr or res.stdout).strip()}")
    return source_tag


def apply_inference_parameters(model_tag, fixed_context, base_params, gpu_vram_bytes=0, model_size=0, strip_sampling=False, strip_system=False):
    """
    Applies inference parameters, context length, and optional system prompt without duplicating or re-hashing weights.
    When strip_sampling or strip_system is True, cleanly rebuilds the Modelfile to remove stale overrides while preserving TEMPLATE and ADAPTER.
    Returns (final_tag, active_num_ctx, native_ctx, show_info).
    """
    info = show_model(model_tag)
    native_ctx = native_context_from_show(info)
    cur_ctx = current_num_ctx_from_show(info)
    if not APPLY_INFERENCE_PARAMETERS:
        return normalize_tag(model_tag), cur_ctx, native_ctx, info

    if fixed_context == "auto" and not model_size:
        norm_target = normalize_tag(model_tag)
        for item in fetch_installed_models():
            if normalize_tag(item.get("name") or item.get("model") or "") == norm_target:
                model_size = int(item.get("size", 0))
                break

    num_ctx = resolve_num_ctx(
        native_ctx, fixed_context,
        model_size=model_size, info=info, gpu_vram_bytes=gpu_vram_bytes
    )
    params = {"num_ctx": num_ctx} if num_ctx else {}
    params.update(base_params)
    if fixed_context is None and not native_ctx:
        log("WARN", f"Native context for '{model_tag}' not detected; falling back to Ollama server default.")

    if parameters_already_match(
        info, params, SYSTEM_PROMPT,
        expect_num_ctx=(num_ctx is not None),
        strip_sampling=strip_sampling,
        strip_system=strip_system
    ):
        final_tag = normalize_tag(model_tag)
        ctx_text = fmt_ctx(num_ctx) if num_ctx else "server default"
        native_text = fmt_ctx(native_ctx) if native_ctx else "unknown"
        log("SKIP", f"Parameters already match: {final_tag} | context {ctx_text} (native {native_text})")
        return final_tag, num_ctx, native_ctx, info

    extra = [build_parameter_lines(params)]
    if SYSTEM_PROMPT.strip():
        extra.append(format_system_directive(SYSTEM_PROMPT))
    extra_block = "\n\n".join(extra) + "\n"

    def _create_with_body(body_text):
        modelfile = get_temp_cache_dir() / f"Modelfile.tune_{hashlib.md5(model_tag.encode()).hexdigest()[:8]}"
        modelfile.write_text(body_text, encoding="utf-8")
        try:
            res = subprocess.run(["ollama", "create", model_tag, "-f", str(modelfile)], capture_output=True, text=True)
            if res.returncode == 0:
                return model_tag, None
            fallback = sanitize_ollama_name(model_tag.split("/")[-1])
            if fallback != normalize_tag(model_tag):
                retry = subprocess.run(["ollama", "create", fallback, "-f", str(modelfile)], capture_output=True, text=True)
                if retry.returncode == 0:
                    return fallback, None
                return None, (retry.stderr or res.stderr or retry.stdout or res.stdout or "").strip()
            return None, (res.stderr or res.stdout or "").strip()
        finally:
            modelfile.unlink(missing_ok=True)

    # Fast path: FROM <model_tag> reuses manifest layer digests directly (~1s) without re-hashing model weight blobs.
    # Rebuild from `ollama show --modelfile` when stripping num_ctx, sampling overrides, or cleared SYSTEM_PROMPT (preserving TEMPLATE & ADAPTER).
    needs_strip_num_ctx = (num_ctx is None and cur_ctx is not None)
    final_tag, err_msg = None, None
    if not needs_strip_num_ctx and not strip_sampling and not strip_system:
        final_tag, err_msg = _create_with_body(f"FROM {model_tag}\n\n{extra_block}")

    if not final_tag:
        show_res = subprocess.run(["ollama", "show", "--modelfile", model_tag], capture_output=True, text=True)
        managed = re.compile(r"^\s*PARAMETER\s+(" + "|".join(MANAGED_PARAM_KEYS) + r")\b", re.IGNORECASE)
        if show_res.returncode == 0 and show_res.stdout.strip():
            lines = [
                ln for ln in show_res.stdout.splitlines()
                if not ln.startswith(MODELFILE_HEADER_PREFIXES) and not managed.match(ln)
            ]
            if SYSTEM_PROMPT.strip() or strip_system:
                lines = strip_system_directives(lines)
            full_body = "\n".join(lines).rstrip() + "\n\n" + extra_block
            final_tag, err_msg = _create_with_body(full_body)

    if not final_tag:
        log("WARN", f"Failed to apply parameters to '{model_tag}': {err_msg or 'unknown error'}")
        return normalize_tag(model_tag), cur_ctx, native_ctx, info

    final_tag = normalize_tag(final_tag)
    ctx_text = fmt_ctx(num_ctx) if num_ctx else "server default"
    native_text = fmt_ctx(native_ctx) if native_ctx else "unknown"
    stripped_parts = []
    if strip_sampling:
        stripped_parts.append("sampling overrides")
    if strip_system:
        stripped_parts.append("system prompt")
    action = f"Parameters applied ({' & '.join(stripped_parts)} stripped)" if stripped_parts else "Parameters applied"
    log("OK", f"{action}: {final_tag} | context {ctx_text} (native {native_text})")
    return final_tag, num_ctx, native_ctx, info


def preload_model_to_vram(model_tag):
    """Preloads the active model into VRAM without generating tokens to eliminate cold-start delay."""
    if not PRELOAD_MODEL_TO_VRAM or not model_tag:
        return None
    log("WARMUP", f"Preloading '{model_tag}' into VRAM ...")
    t0 = time.time()
    try:
        ollama_request(
            "/api/generate",
            {"model": model_tag, "prompt": "", "keep_alive": KEEP_ALIVE_DURATION, "stream": False},
            timeout=600
        )
        elapsed = round(time.time() - t0, 2)
        target_norm = normalize_tag(model_tag)
        ps_entry = next(
            (m for m in fetch_running_models()
             if normalize_tag(m.get("name") or m.get("model") or "") == target_norm),
            None
        )
        size = int((ps_entry or {}).get("size", 0))
        vram = int((ps_entry or {}).get("size_vram", 0))
        gpu_pct = round((vram / size) * 100, 1) if size > 0 else 0.0
        log("OK", f"Model resident in VRAM in {elapsed}s ({fmt_bytes(vram)} / {fmt_bytes(size)} | {gpu_pct}% GPU).")
        return {"status": "loaded", "elapsed_s": elapsed, "size_bytes": size, "vram_bytes": vram, "gpu_pct": gpu_pct}
    except Exception as e:
        log("WARN", f"VRAM preload skipped ({e}). The model will load automatically on first request.")
        return {"status": "failed", "error": str(e)}


# ----------------------------------------------------------------------------
# GGUF & Hugging Face importers (quantization adapts automatically to model)
# ----------------------------------------------------------------------------
def _safe_modelfile_path(file_path, temp_dir, prefix):
    p = Path(file_path).resolve()
    if " " not in str(p):
        return p, None
    link = temp_dir / f"{prefix}_{re.sub(r'[^A-Za-z0-9._-]', '_', p.name)}"
    link.unlink(missing_ok=True)
    link.symlink_to(p)
    return link, link


def select_auxiliary_gguf(repo_files, kind):
    """Selects an optional auxiliary GGUF ('mmproj' or 'lora') from a Hugging Face repo."""
    ggufs = [f for f in repo_files if f.lower().endswith(".gguf")]
    if kind == "mmproj":
        cands = [f for f in ggufs if re.search(r"(?:^|[-_./])(mmproj|projector)(?:[-_./]|$)", f, re.IGNORECASE)]
        pref = ("BF16", "F16", "FP16", "Q8_0")
    elif kind == "lora":
        cands = [
            f for f in ggufs
            if re.search(r"(?:^|[-_./])(lora|adapter)(?:[-_./]|$)", f, re.IGNORECASE)
            and not re.search(r"(?:^|[-_./])(mmproj|projector)(?:[-_./]|$)", f, re.IGNORECASE)
        ]
        pref = ("F16", "BF16", "FP16", "Q8_0")
    else:
        return None
    if not cands:
        return None
    cands = sorted(cands, key=lambda f: (len(f), f))
    for q in pref:
        matched = [f for f in cands if (extract_quant(f) or "").upper() == q]
        if matched:
            return matched[0]
    return cands[0]


def _clean_ollama_stream_segments(raw_text):
    """Splits raw ANSI/spinner Ollama CLI output into clean ASCII text segments."""
    text = re.sub(r"\x1b\[[0-9;?]*[GKHJABCDf]", "\n", raw_text or "")
    text = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", text)
    text = text.replace("\r", "\n")
    text = re.sub(r"[\u2800-\u28ff]+", "\n", text)
    segments = []
    for part in text.splitlines():
        s = re.sub(r"\s+", " ", part).strip()
        if s:
            segments.append(s)
    return segments


def _run_ollama_create_stream(cmd):
    """Runs ollama create while streaming compact unique stages and 20% milestones without spinner spam."""
    out_lines, seen_stages, pct_buckets, last_raw = [], set(), {}, ""
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    for raw_line in proc.stdout:
        for seg in _clean_ollama_stream_segments(raw_line):
            short_seg = re.sub(r"(sha256:[0-9a-f]{12})[0-9a-f]{52}", r"\1", seg, flags=re.IGNORECASE)
            last_raw = short_seg
            m_pct = re.search(r"\b(\d{1,3})%", short_seg)
            if m_pct:
                pct = int(m_pct.group(1))
                bucket = (pct // 20) * 20
                stage_key = re.sub(r"\b\d{1,3}%", "", short_seg).strip().lower()
                if bucket > pct_buckets.get(stage_key, -1) and bucket > 0:
                    pct_buckets[stage_key] = bucket
                    print(f"          {short_seg}", flush=True)
                continue
            if short_seg not in seen_stages:
                seen_stages.add(short_seg)
                out_lines.append(short_seg)
                print(f"          {short_seg}", flush=True)
    rc = proc.wait()
    if not out_lines and last_raw:
        out_lines.append(last_raw)
    return rc, out_lines


def get_ollama_blobs_dir():
    blobs = Path(os.environ.get("OLLAMA_MODELS", "/root/.ollama/models")) / "blobs"
    blobs.mkdir(parents=True, exist_ok=True)
    return blobs


def extract_hf_lfs_sha256(path_info):
    """Extracts the Git LFS/Xet SHA-256 digest from a Hugging Face RepoFile metadata object when available."""
    lfs = getattr(path_info, "lfs", None)
    if lfs is None:
        return None
    sha = lfs.get("sha256") if isinstance(lfs, dict) else getattr(lfs, "sha256", None)
    if isinstance(sha, str):
        sha = sha.strip().lower()
        if re.fullmatch(r"[0-9a-f]{64}", sha):
            return sha
    return None


def compute_file_sha256(file_path):
    """Computes file SHA-256 using native sha256sum (fast) with a Python hashlib fallback."""
    file_path = Path(file_path)
    if shutil.which("sha256sum"):
        res = subprocess.run(["sha256sum", str(file_path)], capture_output=True, text=True)
        if res.returncode == 0 and res.stdout.strip():
            digest = res.stdout.strip().split()[0].lower()
            if re.fullmatch(r"[0-9a-f]{64}", digest):
                return digest
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        while True:
            chunk = f.read(8 * 1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _register_gguf_zerocopy(local_path, safe_alias, delete_source=True, known_sha256=None, expected_size=None):
    """
    Registers a GGUF file in Ollama with zero-copy on the same local NVMe filesystem (no duplicate disk copy
    or local HTTP upload) via blob placement + HEAD /api/blobs verification + POST /api/create.
    Returns (success_bool, fallback_reason_or_none).
    """
    local_path = Path(local_path).resolve()
    if STORE_MODELS_IN_DRIVE:
        return False, "drive_storage"
    try:
        blobs_dir = get_ollama_blobs_dir()
        if str(blobs_dir).startswith("/content/drive"):
            return False, "drive_storage"
        if os.stat(local_path).st_dev != os.stat(blobs_dir).st_dev:
            return False, "cross_device"
    except Exception as e:
        return False, str(e)

    file_size = local_path.stat().st_size
    digest = None
    if known_sha256 and re.fullmatch(r"[0-9a-f]{64}", str(known_sha256).lower()):
        if expected_size is None or int(expected_size) == file_size:
            digest = str(known_sha256).lower()
            log("INFO", "Using Hugging Face metadata SHA-256 for zero-copy registration (no re-hash) ...")
    if not digest:
        log("INFO", "Computing SHA-256 for zero-copy registration into Ollama ...")
        digest = compute_file_sha256(local_path)

    blob_path = blobs_dir / f"sha256-{digest}"
    moved_source, created_link = False, False
    try:
        if not (blob_path.exists() and blob_path.stat().st_size == file_size):
            if delete_source:
                os.replace(local_path, blob_path)
                moved_source = True
            else:
                blob_path.unlink(missing_ok=True)
                os.link(local_path, blob_path)
                created_link = True

        head_req = urllib.request.Request(f"{OLLAMA_API}/api/blobs/sha256:{digest}", method="HEAD")
        with urllib.request.urlopen(head_req, timeout=15) as hresp:
            if hresp.status != 200:
                raise RuntimeError(f"HEAD /api/blobs returned HTTP {hresp.status}")

        file_key = local_path.name if local_path.name.lower().endswith(".gguf") else f"{local_path.name}.gguf"
        payload = json.dumps({
            "model": safe_alias,
            "files": {file_key: f"sha256:{digest}"},
            "stream": True
        }).encode("utf-8")
        req = urllib.request.Request(
            f"{OLLAMA_API}/api/create", data=payload,
            headers={"Content-Type": "application/json"}, method="POST"
        )
        last_status, success = "", False
        with urllib.request.urlopen(req, timeout=1800) as resp:
            for raw in resp:
                line = raw.decode("utf-8", errors="ignore").strip()
                if not line:
                    continue
                try:
                    ev = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if ev.get("error"):
                    raise RuntimeError(ev["error"])
                st = re.sub(r"(sha256:[0-9a-f]{12})[0-9a-f]{52}", r"\1", ev.get("status", ""), flags=re.IGNORECASE)
                if st and st != last_status:
                    print(f"          {st}", flush=True)
                    last_status = st
                if st == "success":
                    success = True
        if not success:
            raise RuntimeError("POST /api/create ended without a success status")
        if delete_source and not moved_source:
            local_path.unlink(missing_ok=True)
        return True, None
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="ignore").strip() or f"HTTP {e.code}"
        try:
            if moved_source and blob_path.exists() and not local_path.exists():
                os.replace(blob_path, local_path)
            elif created_link:
                blob_path.unlink(missing_ok=True)
        except Exception:
            pass
        return False, detail
    except Exception as e:
        try:
            if moved_source and blob_path.exists() and not local_path.exists():
                os.replace(blob_path, local_path)
            elif created_link:
                blob_path.unlink(missing_ok=True)
        except Exception:
            pass
        return False, str(e)


def register_gguf(local_path, alias, delete_source=True, mmproj_path=None, lora_path=None, known_sha256=None, expected_size=None):
    local_path = Path(local_path).resolve()
    temp_dir = get_temp_cache_dir()
    safe_alias = sanitize_ollama_name(alias)
    symlinks = []

    extras = [lbl for lbl, val in (("mmproj", mmproj_path), ("LoRA", lora_path)) if val]
    extra_txt = f" (+ {' & '.join(extras)})" if extras else ""
    log("INFO", f"Registering GGUF in Ollama as '{safe_alias}'{extra_txt} ...")

    if not mmproj_path and not lora_path:
        zc_ok, zc_reason = _register_gguf_zerocopy(
            local_path, safe_alias, delete_source=delete_source,
            known_sha256=known_sha256, expected_size=expected_size
        )
        if zc_ok:
            log("OK", f"Zero-copy registration completed: {safe_alias}")
            return safe_alias
        if zc_reason not in ("drive_storage", "cross_device"):
            log("INFO", f"Zero-copy registration skipped ({zc_reason}); falling back to standard ollama create ...")

    def _run_create(use_mmproj, use_lora):
        src, link = _safe_modelfile_path(local_path, temp_dir, "base")
        if link:
            symlinks.append(link)
        lines = [f"FROM {src}"]
        if use_mmproj:
            mp, mp_link = _safe_modelfile_path(use_mmproj, temp_dir, "mmproj")
            if mp_link:
                symlinks.append(mp_link)
            lines.append(f"FROM {mp}")
        if use_lora:
            lp, lp_link = _safe_modelfile_path(use_lora, temp_dir, "lora")
            if lp_link:
                symlinks.append(lp_link)
            lines.append(f"ADAPTER {lp}")
        modelfile = temp_dir / f"Modelfile.import_{hashlib.md5(safe_alias.encode()).hexdigest()[:8]}"
        modelfile.write_text("\n".join(lines) + "\n", encoding="utf-8")
        try:
            return _run_ollama_create_stream(["ollama", "create", safe_alias, "-f", str(modelfile)])
        finally:
            modelfile.unlink(missing_ok=True)

    try:
        rc, out_lines = _run_create(mmproj_path, lora_path)
        if rc != 0 and (mmproj_path or lora_path):
            err_msg = " | ".join(out_lines[-3:]) if out_lines else f"exit code {rc}"
            if mmproj_path and lora_path:
                fallbacks = [(mmproj_path, None, "without LoRA"), (None, lora_path, "without mmproj"), (None, None, "base model only")]
            else:
                fallbacks = [(None, None, "base model only")]
            for fb_mm, fb_lo, fb_label in fallbacks:
                log("WARN", f"ollama create rejected {'/'.join(extras)} ({err_msg}); retrying ({fb_label}) ...")
                rc, out_lines = _run_create(fb_mm, fb_lo)
                if rc == 0:
                    break
                err_msg = " | ".join(out_lines[-3:]) if out_lines else f"exit code {rc}"
    finally:
        for link in symlinks:
            link.unlink(missing_ok=True)
        if delete_source:
            if mmproj_path:
                Path(mmproj_path).unlink(missing_ok=True)
            if lora_path:
                Path(lora_path).unlink(missing_ok=True)

    if rc != 0:
        detail = " | ".join(out_lines[-3:]) if out_lines else f"exit code {rc}"
        log("FAIL", f"ollama create failed: {detail}")
        return None
    if delete_source:
        local_path.unlink(missing_ok=True)
    return safe_alias


def select_gguf_file(repo_files, exact_file=None, quant_hint=None):
    all_ggufs = [f for f in repo_files if f.lower().endswith(".gguf")]
    if not all_ggufs:
        return None
    if exact_file:
        if exact_file in all_ggufs:
            return exact_file
        base = Path(exact_file).name.lower()
        for f in all_ggufs:
            if Path(f).name.lower() == base:
                return f
        return None

    ggufs = [f for f in all_ggufs if not NON_BASE_GGUF_REGEX.search(f)]
    if not ggufs:
        return None

    def is_primary(f):
        m = SHARD_REGEX.search(f)
        return not m or m.group(1) == "00001"

    candidates = sorted([f for f in ggufs if is_primary(f)], key=lambda f: (len(f), f))
    if quant_hint:
        hinted = [f for f in candidates if (extract_quant(f) or "").upper() == quant_hint.upper()]
        hinted = hinted or [f for f in candidates if quant_hint.lower() in f.lower()]
        return hinted[0] if hinted else None
    if len(candidates) == 1:
        return candidates[0]
    for quant in REPO_DEFAULT_QUANT_ORDER:
        matched = [f for f in candidates if (extract_quant(f) or "").replace("UD-", "") == quant]
        if matched:
            return matched[0]
    return candidates[0] if candidates else None


def find_gguf_shards(repo_files, target_file):
    """Returns (ordered_shards, missing_shards) for single or multi-part sharded GGUF files."""
    m = SHARD_REGEX.search(target_file or "")
    if not m or int(m.group(2)) <= 1:
        return [target_file], []
    total = int(m.group(2))
    prefix = target_file[:m.start()]
    by_lower = {f.lower(): f for f in repo_files}
    found, missing = [], []
    for idx in range(1, total + 1):
        expected = f"{prefix}-{idx:05d}-of-{total:05d}.gguf"
        actual = by_lower.get(expected.lower())
        if actual:
            found.append(actual)
        else:
            missing.append(expected)
    return found, missing


def vram_fit_label_for_size(size_bytes, gpu_vram_bytes):
    """Fast pre-download estimate of weight footprint against GPU VRAM."""
    if not gpu_vram_bytes:
        return "CPU ONLY"
    if not size_bytes:
        return "-"
    ratio = float(size_bytes) / float(gpu_vram_bytes)
    if ratio <= 0.78:
        return "GPU FIT"
    if ratio <= 0.92:
        return "TIGHT VRAM"
    return "HYBRID / CPU OFFLOAD"


def list_hf_quantizations(repo_files, size_map=None):
    """Groups all available GGUF quantization variants (single-file and sharded) in a Hugging Face repo."""
    size_map = size_map or {}
    ggufs = [f for f in repo_files if f.lower().endswith(".gguf") and not NON_BASE_GGUF_REGEX.search(f)]
    if not ggufs:
        return []

    def is_primary(f):
        m = SHARD_REGEX.search(f)
        return not m or m.group(1) == "00001"

    variants, seen = [], set()
    for f in sorted([x for x in ggufs if is_primary(x)], key=lambda x: (len(x), x)):
        shards, missing = find_gguf_shards(repo_files, f)
        quant = extract_quant(f) or extract_quant(str(Path(f).parent)) or Path(f).stem
        key = (quant.upper(), tuple(shards))
        if key in seen:
            continue
        seen.add(key)
        total_bytes = sum(int(size_map.get(s, 0) or 0) for s in shards)
        variants.append({
            "quant": quant,
            "primary": f,
            "shards": shards,
            "shard_count": len(shards),
            "missing": missing,
            "size_bytes": total_bytes
        })
    variants.sort(key=lambda v: (v["size_bytes"] if v["size_bytes"] > 0 else 10 ** 18, v["quant"]))
    return variants


def inspect_hf_repo_quantizations(repo_id, hf_token, gpu_vram_bytes=0, revision=None, prelisted_files=None):
    """Inspects and prints available quantizations in a Hugging Face repo with sizes and GPU VRAM fit."""
    try:
        from huggingface_hub import HfApi
    except ImportError:
        log("FAIL", "huggingface_hub package is not installed.")
        return []
    try:
        api = HfApi(token=hf_token)
        files = prelisted_files if prelisted_files is not None else api.list_repo_files(repo_id=repo_id, revision=revision)
        raw_variants = list_hf_quantizations(files)
        if raw_variants:
            all_paths = []
            for v in raw_variants:
                all_paths.extend(v["shards"])
            size_map = {}
            try:
                for info in api.get_paths_info(repo_id, all_paths, revision=revision):
                    size_map[info.path] = int(getattr(info, "size", 0) or 0)
            except Exception:
                pass
            variants = list_hf_quantizations(files, size_map)
            log("INFO", f"Available GGUF quantizations in {repo_id} ({len(variants)} variants):")
            rows = []
            for v in variants:
                fit_lbl = vram_fit_label_for_size(v["size_bytes"], gpu_vram_bytes)
                part_txt = f"{v['shard_count']} shards" if v["shard_count"] > 1 else "1 file"
                size_txt = fmt_bytes(v["size_bytes"]) if v["size_bytes"] else "unknown size"
                copy_ref = f"hf.co/{repo_id}:{v['quant']}"
                miss_txt = f" (INCOMPLETE: missing {len(v['missing'])} shard(s))" if v["missing"] else ""
                print(f"          {v['quant']:<14} | {size_txt:>10} | {part_txt:<9} | [{fit_lbl:<20}] | {copy_ref}{miss_txt}", flush=True)
                rows.append((v["quant"], {"text": f"{size_txt} | {part_txt} | {copy_ref}{miss_txt}", "badge": (fit_lbl, "ok" if fit_lbl == "GPU FIT" else "warn")}))
            return rows

        st_files = select_safetensors_files(files)
        if st_files:
            weight_count = sum(1 for f in st_files if f.lower().endswith(".safetensors"))
            total_size = 0
            try:
                total_size = sum(int(getattr(p, "size", 0) or 0) for p in api.get_paths_info(repo_id, st_files, revision=revision))
            except Exception:
                pass
            fit_lbl = vram_fit_label_for_size(total_size, gpu_vram_bytes)
            size_txt = fmt_bytes(total_size) if total_size else "unknown size"
            log("INFO", f"{repo_id} uses Safetensors format ({weight_count} weight files, {size_txt}, [{fit_lbl}]). Use hf.co/{repo_id} (native weights) or append :Q4_K_M / :Q8_0.")
            return [("Safetensors", {"text": f"{size_txt} | {weight_count} shards | hf.co/{repo_id} (optional :Q4_K_M / :Q8_0)", "badge": (fit_lbl, "ok" if fit_lbl == "GPU FIT" else "warn")})]

        log("WARN", f"No GGUF or Safetensors variants found in repository {repo_id}.")
        return [("Status", ("No GGUF/Safetensors found", "warn"))]
    except Exception as e:
        log("FAIL", f"Failed to inspect repository {repo_id}: {e}")
        return [("Status", (f"Inspection failed: {e}", "fail"))]


def ensure_llama_gguf_split():
    """Downloads the prebuilt llama-gguf-split binary from official ggml-org/llama.cpp releases."""
    existing = shutil.which("llama-gguf-split")
    if existing:
        return Path(existing)
    if LLAMA_TOOLS_DIR.exists():
        for cand in LLAMA_TOOLS_DIR.rglob("llama-gguf-split"):
            if cand.is_file():
                os.chmod(cand, 0o755)
                return cand

    log("INFO", "Downloading llama-gguf-split (prebuilt llama.cpp CPU utility) for GGUF shard merging ...")
    asset_url, asset_name = None, ""
    try:
        req = urllib.request.Request(
            "https://api.github.com/repos/ggml-org/llama.cpp/releases?per_page=15",
            headers={"User-Agent": APP_NAME, "Accept": "application/vnd.github+json"}
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            releases = json.loads(resp.read().decode("utf-8"))
        for rel in releases:
            if rel.get("draft"):
                continue
            for asset in rel.get("assets") or []:
                name = asset.get("name") or ""
                if re.fullmatch(r"llama-b\d+-bin-ubuntu-x64\.(?:tar\.gz|zip)", name):
                    asset_url = asset.get("browser_download_url")
                    asset_name = name
                    break
            if asset_url:
                break
    except Exception as e:
        log("FAIL", f"Failed to query llama.cpp GitHub releases: {e}")
        return None

    if not asset_url:
        log("FAIL", "Could not locate prebuilt llama-b*-bin-ubuntu-x64 asset in recent llama.cpp releases.")
        return None

    shutil.rmtree(LLAMA_TOOLS_DIR, ignore_errors=True)
    LLAMA_TOOLS_DIR.mkdir(parents=True, exist_ok=True)
    pkg_path = LLAMA_TOOLS_DIR / asset_name
    try:
        subprocess.run(["curl", "-fsSL", "--retry", "3", "-o", str(pkg_path), asset_url], check=True)
        if asset_name.endswith(".tar.gz"):
            subprocess.run(["tar", "-xzf", str(pkg_path), "-C", str(LLAMA_TOOLS_DIR)], check=True)
        else:
            subprocess.run(["unzip", "-q", "-o", str(pkg_path), "-d", str(LLAMA_TOOLS_DIR)], check=True)
    except Exception as e:
        log("FAIL", f"Failed to download/extract llama-gguf-split: {e}")
        return None
    finally:
        pkg_path.unlink(missing_ok=True)

    for cand in LLAMA_TOOLS_DIR.rglob("llama-gguf-split"):
        if cand.is_file():
            os.chmod(cand, 0o755)
            log("OK", f"llama-gguf-split ready: {cand}")
            return cand
    log("FAIL", "llama-gguf-split binary was not found inside the extracted llama.cpp archive.")
    return None


def merge_gguf_shards(first_shard_path, merged_path):
    """Merges multi-part GGUF shards into a single GGUF file using llama-gguf-split --merge."""
    splitter = ensure_llama_gguf_split()
    if not splitter:
        return False
    env = os.environ.copy()
    lib_dir = str(splitter.parent)
    env["LD_LIBRARY_PATH"] = lib_dir + (":" + env["LD_LIBRARY_PATH"] if env.get("LD_LIBRARY_PATH") else "")
    log("INFO", f"Merging GGUF shards -> {Path(merged_path).name} ...")
    out_lines = []
    proc = subprocess.Popen(
        [str(splitter), "--merge", str(first_shard_path), str(merged_path)],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", env=env
    )
    for raw_line in proc.stdout:
        s = raw_line.strip()
        if s:
            out_lines.append(s)
            print(f"          {s}", flush=True)
    rc = proc.wait()
    if rc != 0 or not Path(merged_path).exists() or Path(merged_path).stat().st_size == 0:
        log("FAIL", f"GGUF shard merge failed: {' | '.join(out_lines[-3:]) if out_lines else f'exit {rc}'}")
        Path(merged_path).unlink(missing_ok=True)
        return False
    log("OK", f"Shard merge completed ({fmt_bytes(Path(merged_path).stat().st_size)}).")
    return True


def normalize_ollama_quantize(quant_hint):
    """Maps an optional quantization suffix to a valid Ollama --quantize value."""
    if not quant_hint:
        return None
    key = re.sub(r"[^a-z0-9_]", "", str(quant_hint).strip().lower().replace("-", "_"))
    return OLLAMA_QUANTIZE_MAP.get(key)


def select_safetensors_files(repo_files):
    """Selects top-level Safetensors weights, config, and tokenizer files while skipping duplicate consolidated blobs."""
    top_files = [f for f in repo_files if "/" not in f]
    if "config.json" not in top_files:
        return []
    st_files = sorted(f for f in top_files if f.lower().endswith(".safetensors"))
    if not st_files:
        return []
    hf_std = [f for f in st_files if not f.lower().startswith("consolidated")]
    if hf_std:
        st_files = hf_std
    meta_files = sorted(
        f for f in top_files
        if not f.lower().endswith(".safetensors")
        and (f.lower().endswith(SAFETENSORS_ALLOWED_EXTS) or f.lower() in SAFETENSORS_EXTRA_FILES)
    )
    return st_files + meta_files


def register_safetensors_dir(local_dir, alias, quantize=None, delete_source=True):
    local_dir = Path(local_dir).resolve()
    temp_dir = get_temp_cache_dir()
    safe_alias = sanitize_ollama_name(alias)
    source = local_dir
    if " " in str(local_dir):
        source = temp_dir / ("st_" + hashlib.md5(str(local_dir).encode()).hexdigest()[:8])
        if source.is_symlink() or source.exists():
            source.unlink(missing_ok=True)
        source.symlink_to(local_dir, target_is_directory=True)
    modelfile = temp_dir / f"Modelfile.st_{hashlib.md5(safe_alias.encode()).hexdigest()[:8]}"
    modelfile.write_text(f"FROM {source}\n", encoding="utf-8")

    cmd = ["ollama", "create", safe_alias, "-f", str(modelfile)]
    if quantize:
        cmd += ["--quantize", quantize]
    q_label = f" (quantize {quantize})" if quantize else " (native model weights)"
    log("INFO", f"Importing Safetensors into Ollama as '{safe_alias}'{q_label} ...")

    try:
        rc, out_lines = _run_ollama_create_stream(cmd)
    finally:
        modelfile.unlink(missing_ok=True)
        if source != local_dir:
            source.unlink(missing_ok=True)

    if rc != 0:
        detail = " | ".join(out_lines[-3:]) if out_lines else f"exit code {rc}"
        log("FAIL", f"Safetensors import failed: {detail}")
        log("INFO", "Note: Ollama's built-in Safetensors importer supports unquantized FP16/BF16/F32 weights on standard architectures (Llama, Qwen, Mistral, Gemma, Phi, etc.). For AWQ/GPTQ/FP8 or custom architectures, use a GGUF repository.")
        return None
    if delete_source:
        shutil.rmtree(local_dir, ignore_errors=True)
    return safe_alias


def download_optional_aux_ggufs(repo_id, files, dl_dir, hf_token, revision=None):
    """Optionally downloads mmproj and/or LoRA adapter GGUF files based on Cell 1 toggles."""
    from huggingface_hub import hf_hub_download
    mmproj_path, lora_path = None, None
    mmproj_file = select_auxiliary_gguf(files, "mmproj")
    lora_file = select_auxiliary_gguf(files, "lora")
    if mmproj_file:
        if INCLUDE_MMPROJ_VISION:
            log("INFO", f"Downloading vision projector (mmproj): {mmproj_file}")
            try:
                mmproj_path = hf_hub_download(repo_id=repo_id, filename=mmproj_file, revision=revision, local_dir=str(dl_dir), token=hf_token)
            except Exception as e:
                log("WARN", f"Failed to download optional mmproj ({e}); continuing with base model.")
        else:
            log("INFO", f"Vision mmproj file available ({mmproj_file}), skipped (enable INCLUDE_MMPROJ_VISION if needed).")
    if lora_file:
        if INCLUDE_LORA_ADAPTER:
            log("INFO", f"Downloading LoRA adapter: {lora_file}")
            try:
                lora_path = hf_hub_download(repo_id=repo_id, filename=lora_file, revision=revision, local_dir=str(dl_dir), token=hf_token)
            except Exception as e:
                log("WARN", f"Failed to download optional LoRA adapter ({e}); continuing with base model.")
        else:
            log("INFO", f"LoRA adapter file available ({lora_file}), skipped (enable INCLUDE_LORA_ADAPTER if needed).")
    return mmproj_path, lora_path


def hf_download_and_register(repo_id, hf_token, exact_file=None, quant_hint=None, revision=None, alias=None, prefer_safetensors=False, prelisted_files=None, gpu_vram_bytes=0, installed_names=None):
    try:
        from huggingface_hub import HfApi, hf_hub_download, snapshot_download
    except ImportError:
        log("FAIL", "huggingface_hub package is not installed.")
        return None, False
    dl_dir = get_temp_cache_dir() / f"hf_{hashlib.md5(f'{repo_id}:{exact_file}:{quant_hint}:{revision}'.encode()).hexdigest()[:8]}"
    try:
        api = HfApi(token=hf_token)
        files = prelisted_files if prelisted_files is not None else api.list_repo_files(repo_id=repo_id, revision=revision)
        target = None if prefer_safetensors else select_gguf_file(files, exact_file=exact_file, quant_hint=quant_hint)

        if target:
            shards, missing = find_gguf_shards(files, target)
            if missing:
                log("FAIL", f"Incomplete GGUF shards in {repo_id}; missing: {', '.join(missing)}")
                return None, False

            if len(shards) > 1:
                quant = extract_quant(shards[0]) or extract_quant(str(Path(shards[0]).parent)) or quant_hint or "latest"
                repo_name = re.sub(r"[-_.]?gguf$", "", repo_id.split("/")[-1], flags=re.IGNORECASE)
                expected_tag = alias or sanitize_ollama_name(repo_name, tag=quant)
                matched = match_installed_tag(expected_tag, installed_names)
                if matched:
                    log("SKIP", f"Model already installed in Ollama: {matched} (download skipped; remove via REMOVE_OLLAMA_MODELS to force re-download).")
                    return matched, True

                total_size = 0
                try:
                    infos = api.get_paths_info(repo_id, shards, revision=revision)
                    total_size = sum(int(getattr(p, "size", 0) or 0) for p in infos)
                except Exception:
                    total_size = 0
                free_dest = free_disk_bytes()
                free_cache = free_disk_bytes(get_temp_cache_dir())
                size_txt = f" ({fmt_bytes(total_size)})" if total_size else ""
                log("INFO", f"Sharded GGUF detected: {len(shards)} parts{size_txt}")
                if total_size and (total_size > free_cache or total_size > free_dest):
                    log("FAIL", f"Insufficient disk space for sharded GGUF: required at least {fmt_bytes(total_size)}, available cache {fmt_bytes(free_cache)} / target {fmt_bytes(free_dest)}.")
                    return None, False
                if total_size and total_size * 2 > free_cache:
                    log("WARN", f"Merging GGUF shards temporarily requires ~2x total size ({fmt_bytes(total_size * 2)}) on local NVMe cache; available {fmt_bytes(free_cache)}.")

                dl_dir.mkdir(parents=True, exist_ok=True)
                log("INFO", f"Downloading {len(shards)} GGUF shard parts from Hugging Face Hub ...")
                snapshot_download(
                    repo_id=repo_id, revision=revision, local_dir=str(dl_dir),
                    allow_patterns=[glob.escape(s) for s in shards], token=hf_token,
                    max_workers=16
                )
                print(flush=True)
                local_shards = [dl_dir / s for s in shards]
                if not all(p.is_file() for p in local_shards):
                    log("FAIL", "Some GGUF shard files were missing after download.")
                    return None, False

                merged_path = dl_dir / f"{sanitize_ollama_name(repo_name, tag=quant).replace(':', '_')}.gguf"
                if not merge_gguf_shards(local_shards[0], merged_path):
                    return None, False
                for p in local_shards:
                    p.unlink(missing_ok=True)
                mmproj_path, lora_path = download_optional_aux_ggufs(repo_id, files, dl_dir, hf_token, revision=revision)
                return register_gguf(
                    merged_path, expected_tag,
                    delete_source=True, mmproj_path=mmproj_path, lora_path=lora_path
                ), False

            quant = extract_quant(target) or "latest"
            repo_name = re.sub(r"[-_.]?gguf$", "", repo_id.split("/")[-1], flags=re.IGNORECASE)
            expected_tag = alias or sanitize_ollama_name(repo_name, tag=quant)
            matched = match_installed_tag(expected_tag, installed_names)
            if matched:
                log("SKIP", f"Model already installed in Ollama: {matched} (download skipped; remove via REMOVE_OLLAMA_MODELS to force re-download).")
                return matched, True

            size, lfs_sha256 = None, None
            try:
                pinfo = api.get_paths_info(repo_id, [target], revision=revision)[0]
                size = getattr(pinfo, "size", None)
                lfs_sha256 = extract_hf_lfs_sha256(pinfo)
            except Exception:
                pass
            free_dest = free_disk_bytes()
            free_cache = free_disk_bytes(get_temp_cache_dir())
            free_min = min(free_dest, free_cache)
            log("INFO", f"GGUF file: {target}" + (f" ({fmt_bytes(size)})" if size else ""))
            if size and size > free_min:
                log("FAIL", f"Insufficient disk space: required {fmt_bytes(size)}, available cache {fmt_bytes(free_cache)} / target {fmt_bytes(free_dest)}.")
                return None, False
            if size and (not STORE_MODELS_IN_DRIVE) and (INCLUDE_MMPROJ_VISION or INCLUDE_LORA_ADAPTER) and size * 2 > free_dest:
                log("WARN", "GGUF import with auxiliary files temporarily needs ~2x file size; import may fail if disk fills up.")

            dl_dir.mkdir(parents=True, exist_ok=True)
            local_file = hf_hub_download(
                repo_id=repo_id, filename=target, revision=revision,
                local_dir=str(dl_dir), token=hf_token
            )
            print(flush=True)
            mmproj_path, lora_path = download_optional_aux_ggufs(repo_id, files, dl_dir, hf_token, revision=revision)
            return register_gguf(
                local_file, expected_tag,
                delete_source=True, mmproj_path=mmproj_path, lora_path=lora_path,
                known_sha256=lfs_sha256, expected_size=size
            ), False

        # Automatic fallback to Safetensors when no GGUF exists (or a .safetensors link was provided)
        st_files = select_safetensors_files(files) if not exact_file else []
        if st_files:
            ollama_quant = normalize_ollama_quantize(quant_hint)
            tag_suffix = ollama_quant.lower() if ollama_quant else "latest"
            repo_name = repo_id.split("/")[-1]
            expected_tag = alias or sanitize_ollama_name(repo_name, tag=tag_suffix)
            matched = match_installed_tag(expected_tag, installed_names)
            if matched:
                log("SKIP", f"Model already installed in Ollama: {matched} (download skipped; remove via REMOVE_OLLAMA_MODELS to force re-download).")
                return matched, True

            weight_count = sum(1 for f in st_files if f.lower().endswith(".safetensors"))
            meta_count = len(st_files) - weight_count
            total_size = 0
            try:
                infos = api.get_paths_info(repo_id, st_files, revision=revision)
                total_size = sum(int(getattr(p, "size", 0) or 0) for p in infos)
            except Exception:
                total_size = 0
            free_dest = free_disk_bytes()
            free_cache = free_disk_bytes(get_temp_cache_dir())
            free_min = min(free_dest, free_cache)
            size_txt = f" ({fmt_bytes(total_size)})" if total_size else ""
            log("INFO", f"Safetensors format detected: {weight_count} weight file(s) + {meta_count} config/tokenizer file(s){size_txt}")
            if total_size and total_size > free_min:
                log("FAIL", f"Insufficient disk space for Safetensors: required {fmt_bytes(total_size)}, available cache {fmt_bytes(free_cache)} / target {fmt_bytes(free_dest)}. Consider a smaller GGUF release.")
                return None, False
            if total_size and (not STORE_MODELS_IN_DRIVE) and total_size * 2 > free_dest:
                log("WARN", "Converting Safetensors in Ollama temporarily needs ~2x model size; if disk runs low, consider a GGUF repo or append :Q4_K_M.")

            if quant_hint and not ollama_quant:
                log("WARN", f"Quantization '{quant_hint}' is not supported by Ollama --quantize; importing native model weights.")

            dl_dir.mkdir(parents=True, exist_ok=True)
            log("INFO", f"Downloading {len(st_files)} Safetensors files from Hugging Face Hub ...")
            snapshot_download(
                repo_id=repo_id, revision=revision, local_dir=str(dl_dir),
                allow_patterns=[glob.escape(f) for f in st_files], token=hf_token,
                max_workers=16
            )
            print(flush=True)
            cfg_path = dl_dir / "config.json"
            if cfg_path.exists():
                try:
                    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
                    qcfg = cfg.get("quantization_config")
                    if isinstance(qcfg, dict) and qcfg.get("quant_method"):
                        log("WARN", f"Safetensors repo declares quantization_config ({qcfg.get('quant_method')}); Ollama's converter may reject pre-quantized Safetensors.")
                except Exception:
                    pass
            return register_safetensors_dir(
                dl_dir, expected_tag,
                quantize=ollama_quant, delete_source=True
            ), False

        if "adapter_config.json" in files and "config.json" not in files:
            log("FAIL", f"Repository {repo_id} contains only a LoRA adapter (adapter_config.json without a base model) and cannot be imported standalone.")
            return None, False
        wanted = exact_file or quant_hint or ".gguf or .safetensors (+ config.json) files"
        log("FAIL", f"Could not find {wanted} in repository {repo_id}.")
        if (quant_hint or exact_file) and list_hf_quantizations(files):
            inspect_hf_repo_quantizations(repo_id, hf_token, gpu_vram_bytes=gpu_vram_bytes, revision=revision, prelisted_files=files)
        return None, False
    except Exception as e:
        msg = str(e)
        if "401" in msg or "403" in msg or "gated" in msg.lower():
            log("FAIL", f"Hugging Face access denied ({repo_id}). Ensure HF_TOKEN is configured in Colab Secrets and gated repo access is granted.")
        else:
            log("FAIL", f"Hugging Face Hub download failed: {msg}")
        return None, False
    finally:
        shutil.rmtree(dl_dir, ignore_errors=True)


def download_url_and_register(url, hf_token=None, alias=None, installed_names=None):
    filename = urllib.parse.unquote(urllib.parse.urlsplit(url).path).split("/")[-1]
    if not filename.lower().endswith(".gguf"):
        filename = "custom_model.gguf"
    quant = extract_quant(filename) or "latest"
    stem = QUANT_REGEX.sub("", Path(filename).stem).strip("-_.") or Path(filename).stem
    expected_tag = alias or sanitize_ollama_name(stem, tag=quant)
    matched = match_installed_tag(expected_tag, installed_names)
    if matched:
        log("SKIP", f"Model already installed in Ollama: {matched} (download skipped; remove via REMOVE_OLLAMA_MODELS to force re-download).")
        return matched, True

    local_path = get_temp_cache_dir() / re.sub(r"[^A-Za-z0-9._-]", "_", filename)
    log("INFO", f"Downloading directly: {filename}")
    cmd = ["curl", "-L", "--fail", "--retry", "3", "--progress-bar", "-C", "-", "-o", str(local_path), url]
    if hf_token and "huggingface.co" in url:
        cmd[1:1] = ["-H", f"Authorization: Bearer {hf_token}"]
    if subprocess.run(cmd).returncode != 0 or not local_path.exists():
        log("FAIL", "Direct download failed.")
        local_path.unlink(missing_ok=True)
        return None, False
    return register_gguf(local_path, expected_tag, delete_source=True), False


def find_local_gguf(filename, dirs):
    for root in (dirs["models"], dirs["base"], Path("/content")):
        if root.exists():
            for match in root.rglob(filename):
                if match.is_file():
                    return match
    return None


def parse_model_input(raw_input):
    item = raw_input.strip().strip('"').strip("'")
    item = re.sub(r"^ollama\s+(?:pull|run)\s+", "", item, flags=re.IGNORECASE).strip()
    if not item:
        return None

    local = Path(item)
    if item.lower().endswith(".gguf") and local.is_file():
        return {"type": "local_gguf", "path": str(local)}
    if local.is_dir() and (local / "config.json").is_file() and any(local.glob("*.safetensors")):
        return {"type": "local_safetensors", "path": str(local)}

    if item.lower().startswith(("hf.co/", "huggingface.co/")):
        item = "https://huggingface.co/" + item.split("/", 1)[1]

    parsed = urllib.parse.urlsplit(item)
    if parsed.scheme in ("http", "https"):
        host = parsed.netloc.lower()
        path = urllib.parse.unquote(parsed.path)
        parts = [p for p in path.split("/") if p]

        if host.endswith("huggingface.co") or host == "hf.co":
            if parts and parts[0] == "models":
                parts = parts[1:]
            if len(parts) >= 2:
                owner, name = parts[0], parts[1]
                quant = None
                if ":" in name:
                    name, quant = name.split(":", 1)
                repo_id = f"{owner}/{name}"
                if len(parts) >= 5 and parts[2] in ("resolve", "blob", "raw") and path.lower().endswith(".gguf"):
                    return {"type": "hf_file", "repo_id": repo_id, "revision": parts[3], "file": "/".join(parts[4:])}
                if len(parts) >= 5 and parts[2] in ("resolve", "blob", "raw") and path.lower().endswith(".safetensors"):
                    return {"type": "hf_safetensors", "repo_id": repo_id, "revision": parts[3], "quant": quant or None}
                if len(parts) >= 5 and parts[2] == "tree" and not quant:
                    quant = extract_quant(parts[4])
                res_repo = {"type": "hf_repo", "repo_id": repo_id, "quant": quant or None}
                if len(parts) >= 4 and parts[2] == "tree" and parts[3] != "main":
                    res_repo["revision"] = parts[3]
                return res_repo
            return {"type": "invalid", "reason": "Hugging Face URL does not contain owner/repo."}

        if host.endswith("ollama.com"):
            if parts and parts[0] == "library":
                parts = parts[1:]
            if parts and parts[-1] in ("tags", "blobs"):
                parts = parts[:-1]
            if parts:
                return {"type": "ollama", "tag": "/".join(parts[:2])}
            return {"type": "invalid", "reason": "ollama.com URL does not contain a model name."}

        if path.lower().endswith(".gguf"):
            clean = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, parsed.path, parsed.query, ""))
            return {"type": "url_gguf", "url": clean}
        return {"type": "invalid", "reason": "Unrecognized model URL."}

    if item.lower().endswith(".gguf") and "/" not in item:
        return {"type": "bare_gguf", "file": item}
    return {"type": "ollama", "tag": item}


def acquire_model(raw, alias, hf_token, dirs, gpu_vram_bytes=0, installed_names=None, source_map=None):
    """Downloads or imports a single model (or skips it when already installed) -> (ollama_tag, reused_bool)."""
    target = parse_model_input(raw)
    if not target:
        return None, False
    print()
    log("TASK", raw)
    kind = target["type"]

    if kind == "invalid":
        log("FAIL", target["reason"])
        return None, False

    installed_names = installed_names or []
    source_map = source_map or {}

    if alias:
        matched_alias = match_installed_tag(sanitize_ollama_name(alias), installed_names)
        if matched_alias:
            log("SKIP", f"Model already installed in Ollama: {matched_alias} (download skipped; remove via REMOVE_OLLAMA_MODELS to force re-download).")
            return matched_alias, True

    mapped_tag = source_map.get(normalize_source_key(raw))
    matched_mapped = match_installed_tag(mapped_tag, installed_names) if mapped_tag else None
    if matched_mapped:
        final_reused = copy_model(matched_mapped, alias) if alias else matched_mapped
        log("SKIP", f"Model already installed in Ollama: {final_reused} (download skipped; remove via REMOVE_OLLAMA_MODELS to force re-download).")
        return final_reused, True

    if kind == "ollama":
        matched = match_installed_tag(target["tag"], installed_names)
        if matched:
            final_reused = copy_model(matched, alias) if alias else matched
            log("SKIP", f"Model already installed in Ollama: {final_reused} (download skipped; remove via REMOVE_OLLAMA_MODELS to force re-download).")
            return final_reused, True
        if not pull_model(target["tag"]):
            return None, False
        return (copy_model(target["tag"], alias) if alias else target["tag"]), False

    if kind == "hf_repo":
        rev = target.get("revision")
        log("INFO", f"Repository: {target['repo_id']} | Quantization: {target['quant'] or 'repository default'}" + (f" | Rev: {rev}" if rev else ""))
        prelisted, selected_gguf = None, None
        try:
            from huggingface_hub import HfApi
            prelisted = HfApi(token=hf_token).list_repo_files(repo_id=target["repo_id"], revision=rev)
            selected_gguf = select_gguf_file(prelisted, quant_hint=target["quant"])
        except Exception:
            prelisted = None

        can_direct_pull = not rev
        pull_quant = target["quant"]
        if prelisted is not None:
            if not selected_gguf:
                can_direct_pull = False
            else:
                shards, _ = find_gguf_shards(prelisted, selected_gguf)
                if len(shards) > 1 or (INCLUDE_LORA_ADAPTER and select_auxiliary_gguf(prelisted, "lora")):
                    can_direct_pull = False
                elif not pull_quant:
                    pull_quant = extract_quant(selected_gguf)
                    if not pull_quant and any(
                        NON_BASE_GGUF_REGEX.search(f) and "mmproj" not in f.lower()
                        for f in prelisted if f.lower().endswith(".gguf")
                    ):
                        can_direct_pull = False

        if can_direct_pull:
            ref = f"hf.co/{target['repo_id']}" + (f":{pull_quant}" if pull_quant else "")
            repo_clean = re.sub(r"[-_.]?gguf$", "", target["repo_id"].split("/")[-1], flags=re.IGNORECASE)
            matched = match_installed_tag(ref, installed_names) or (
                match_installed_tag(sanitize_ollama_name(repo_clean, tag=pull_quant), installed_names) if pull_quant else None
            )
            if matched:
                final_reused = copy_model(matched, alias) if alias else matched
                log("SKIP", f"Model already installed in Ollama: {final_reused} (download skipped; remove via REMOVE_OLLAMA_MODELS to force re-download).")
                return final_reused, True
            if pull_model(ref, quiet_fail=True):
                return (copy_model(ref, alias) if alias else ref), False
            log("INFO", "Direct Ollama pull unavailable; switching to Hugging Face Hub ...")

        return hf_download_and_register(
            target["repo_id"], hf_token, quant_hint=target["quant"],
            revision=rev, alias=alias, prelisted_files=prelisted,
            gpu_vram_bytes=gpu_vram_bytes, installed_names=installed_names
        )

    if kind == "hf_safetensors":
        log("INFO", f"Safetensors repository: {target['repo_id']} (rev: {target['revision']})")
        return hf_download_and_register(
            target["repo_id"], hf_token, quant_hint=target["quant"],
            revision=target["revision"], alias=alias, prefer_safetensors=True,
            gpu_vram_bytes=gpu_vram_bytes, installed_names=installed_names
        )

    if kind == "hf_file":
        log("INFO", f"Repository: {target['repo_id']} | File: {target['file']}")
        tag, reused = hf_download_and_register(
            target["repo_id"], hf_token, exact_file=target["file"],
            revision=target["revision"], alias=alias,
            gpu_vram_bytes=gpu_vram_bytes, installed_names=installed_names
        )
        if tag:
            return tag, reused
        if not SHARD_REGEX.search(target["file"]):
            url = f"https://huggingface.co/{target['repo_id']}/resolve/{target['revision']}/{target['file']}"
            return download_url_and_register(url, hf_token, alias, installed_names=installed_names)
        return None, False

    if kind == "url_gguf":
        return download_url_and_register(target["url"], hf_token, alias, installed_names=installed_names)

    if kind == "local_gguf":
        path = Path(target["path"])
        quant = extract_quant(path.name) or "latest"
        m = SHARD_REGEX.search(path.name)
        if m and int(m.group(2)) > 1:
            siblings = [p.name for p in path.parent.iterdir() if p.is_file()]
            shards, missing = find_gguf_shards(siblings, path.name)
            if missing:
                log("FAIL", f"Incomplete local GGUF shards in {path.parent}; missing: {', '.join(missing)}")
                return None, False
            first_shard = path.parent / shards[0]
            base_stem = SHARD_REGEX.sub("", shards[0])
            expected_tag = alias or sanitize_ollama_name(base_stem, tag=quant)
            matched = match_installed_tag(expected_tag, installed_names)
            if matched:
                log("SKIP", f"Model already installed in Ollama: {matched} (import skipped; remove via REMOVE_OLLAMA_MODELS to force re-import).")
                return matched, True
            merged = get_temp_cache_dir() / f"merged_{hashlib.md5(str(first_shard).encode()).hexdigest()[:8]}.gguf"
            if not merge_gguf_shards(first_shard, merged):
                return None, False
            return register_gguf(merged, expected_tag, delete_source=True), False
        expected_tag = alias or sanitize_ollama_name(path.stem, tag=quant)
        matched = match_installed_tag(expected_tag, installed_names)
        if matched:
            log("SKIP", f"Model already installed in Ollama: {matched} (import skipped; remove via REMOVE_OLLAMA_MODELS to force re-import).")
            return matched, True
        return register_gguf(path, expected_tag, delete_source=False), False

    if kind == "local_safetensors":
        path = Path(target["path"])
        expected_tag = alias or sanitize_ollama_name(path.name, tag="latest")
        matched = match_installed_tag(expected_tag, installed_names)
        if matched:
            log("SKIP", f"Model already installed in Ollama: {matched} (import skipped; remove via REMOVE_OLLAMA_MODELS to force re-import).")
            return matched, True
        return register_safetensors_dir(path, expected_tag, delete_source=False), False

    if kind == "bare_gguf":
        found = find_local_gguf(target["file"], dirs)
        if not found:
            log("FAIL", "Bare .gguf filename provided and file was not found in /content or Google Drive.")
            return None, False
        log("OK", f"File found: {found}")
        quant = extract_quant(found.name) or "latest"
        expected_tag = alias or sanitize_ollama_name(found.stem, tag=quant)
        matched = match_installed_tag(expected_tag, installed_names)
        if matched:
            log("SKIP", f"Model already installed in Ollama: {matched} (import skipped; remove via REMOVE_OLLAMA_MODELS to force re-import).")
            return matched, True
        return register_gguf(found, expected_tag, delete_source=False), False
    return None, False


# ----------------------------------------------------------------------------
# Core pipeline steps
# ----------------------------------------------------------------------------
def setup_storage_and_gpu():
    log_step(1, "Google Drive Initialization & Hardware Inspection")
    try:
        from google.colab import drive
        if not os.path.ismount("/content/drive"):
            drive.mount("/content/drive")
    except Exception as e:
        raise RuntimeSetupError(
            "Google Drive Mount Failed",
            str(e),
            ["Authorize Google Drive access in the Colab prompt.",
             "Ensure no stray local directory exists at /content/drive, then re-run Cell 1."]
        )

    base_dir = Path(DRIVE_WORKSPACE)
    dirs = {
        "base": base_dir,
        "models": base_dir / "models",
        "outputs": base_dir / "outputs",
        "logs": base_dir / "logs",
        "history": base_dir / "chat_history",
        "librechat_data": base_dir / "librechat_data",
        "security": base_dir / "security",
        "cache": base_dir / "service_cache"
    }
    for d in dirs.values():
        d.mkdir(parents=True, exist_ok=True)
    os.environ["WORKSPACE_DIR"] = str(base_dir)
    os.environ["OUTPUT_DIR"] = str(dirs["outputs"])
    os.environ["HISTORY_DIR"] = str(dirs["history"])
    log("OK", f"Google Drive workspace: {base_dir}")

    gpu = {"name": "Not detected", "vram_total": "-", "vram_free": "-", "vram_total_bytes": 0, "vram_free_bytes": 0}
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,memory.total,memory.free", "--format=csv,noheader,nounits"],
            text=True
        ).strip().splitlines()[0].split(",")
        total_mib = int(float(out[1]))
        try:
            free_mib = int(float(out[2]))
        except Exception:
            free_mib = 0
        gpu = {
            "name": out[0].strip(),
            "vram_total": f"{total_mib / 1024:.1f} GB",
            "vram_free": f"{free_mib / 1024:.1f} GB",
            "vram_total_bytes": total_mib * 1024 * 1024,
            "vram_free_bytes": free_mib * 1024 * 1024
        }
        log("OK", f"GPU: {gpu['name']} | VRAM {gpu['vram_total']} (free {gpu['vram_free']})")
    except Exception:
        log("WARN", "No GPU detected. Enable a GPU via Runtime -> Change runtime type for optimal performance.")
    return dirs, gpu


def activate_anti_disconnect(logs_dir):
    log_step(2, "Anti-Disconnect Runtime Configuration")
    prev_stop = getattr(sys, "_bamboy_heartbeat_stop", None)
    if prev_stop is not None:
        prev_stop.set()
        sys._bamboy_heartbeat_stop = None

    if not ENABLE_ANTI_DISCONNECT:
        try:
            from IPython.display import display, Javascript
            display(Javascript("if (window._colabAntiDisconnectTimer) { clearInterval(window._colabAntiDisconnectTimer); window._colabAntiDisconnectTimer = null; }"))
        except Exception:
            pass
        log("INFO", "Anti-disconnect disabled.")
        return

    interval_ms = int(HEARTBEAT_INTERVAL_SEC) * 1000
    try:
        from IPython.display import display, Javascript
        display(Javascript(f"""
        (function() {{
            if (window._colabAntiDisconnectTimer) clearInterval(window._colabAntiDisconnectTimer);
            window._colabAntiDisconnectTimer = setInterval(function() {{
                var connectBtn = document.querySelector("colab-connect-button");
                if (connectBtn && connectBtn.shadowRoot) {{
                    var btn = connectBtn.shadowRoot.querySelector("#connect");
                    if (btn && btn.innerText && btn.innerText.toLowerCase().includes("reconnect")) btn.click();
                }}
                var okBtn = document.querySelector("mwc-button[dialogAction='ok']");
                if (okBtn) okBtn.click();
                window.dispatchEvent(new Event("mousemove"));
            }}, {interval_ms});
        }})();
        """))
        log("OK", f"Browser keep-alive enabled (interval {HEARTBEAT_INTERVAL_SEC}s).")
    except Exception as e:
        log("WARN", f"JavaScript injection skipped: {e}")

    stop_evt = threading.Event()
    sys._bamboy_heartbeat_stop = stop_evt
    interval = max(30, int(HEARTBEAT_INTERVAL_SEC))

    def _heartbeat_loop():
        LOCAL_LOG_DIR.mkdir(parents=True, exist_ok=True)
        status_file = LOCAL_LOG_DIR / "runtime_heartbeat.log"
        while not stop_evt.wait(interval):
            status = "ALIVE" if ollama_alive() else "OFFLINE"
            try:
                status_file.write_text(f"{datetime.now().isoformat()} | OLLAMA_STATUS={status}\n", encoding="utf-8")
            except Exception:
                pass

    threading.Thread(target=_heartbeat_loop, daemon=True).start()
    log("OK", "Background health monitor enabled.")


def build_ollama_env(dirs, fixed_context):
    effective_fa = bool(FLASH_ATTENTION) or (KV_CACHE_TYPE != "f16")
    if not FLASH_ATTENTION and KV_CACHE_TYPE != "f16":
        log("WARN", f"FLASH_ATTENTION automatically enabled because KV_CACHE_TYPE='{KV_CACHE_TYPE}' requires Flash Attention in Ollama.")
    env = {
        "OLLAMA_HOST": "127.0.0.1:11434",
        "OLLAMA_ORIGINS": "*",
        "OLLAMA_FLASH_ATTENTION": "1" if effective_fa else "0",
        "OLLAMA_KV_CACHE_TYPE": KV_CACHE_TYPE,
        "OLLAMA_KEEP_ALIVE": KEEP_ALIVE_DURATION,
        "OLLAMA_NUM_PARALLEL": str(NUM_PARALLEL_REQUESTS),
        "OLLAMA_MAX_LOADED_MODELS": str(MAX_LOADED_MODELS),
        "OLLAMA_DEBUG": "0"
    }
    if isinstance(fixed_context, int):
        env["OLLAMA_CONTEXT_LENGTH"] = str(fixed_context)
    if STORE_MODELS_IN_DRIVE:
        env["OLLAMA_MODELS"] = str(dirs["models"])
    return env


def stop_existing_ollama():
    subprocess.run(["pkill", "-TERM", "-f", "ollama serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(16):
        if not ollama_alive() and subprocess.run(["pgrep", "-f", "ollama serve"], stdout=subprocess.DEVNULL).returncode != 0:
            return
        time.sleep(0.5)
    subprocess.run(["pkill", "-KILL", "-f", "ollama serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)


def install_and_start_ollama(dirs, fixed_context, context_label):
    log_step(3, "Ollama Server Installation & Optimization")
    if any(shutil.which(b) is None for b in ("zstd", "curl", "lspci", "lshw")):
        log("INFO", "Installing system dependencies (pciutils, lshw, zstd, curl) ...")
        subprocess.run("apt-get update -qq && apt-get install -y -qq pciutils lshw zstd curl > /dev/null",
                       shell=True, check=True)

    if shutil.which("ollama") is None:
        log("INFO", "Downloading and installing latest Ollama release ...")
        subprocess.run("curl -fsSL https://ollama.com/install.sh | sh > /dev/null", shell=True, check=True)
    version = subprocess.run(["ollama", "--version"], capture_output=True, text=True).stdout.strip()
    version = re.sub(r"(?i)^.*version\s+(is\s+)?", "", version.splitlines()[-1] if version else "") or "installed"
    log("OK", f"Ollama {version}")

    ensure_pip_packages([("huggingface_hub", "huggingface_hub")], optional=False)
    ensure_pip_packages([("hf_xet", "hf_xet")], optional=True)

    env = build_ollama_env(dirs, fixed_context)
    for key in ("OLLAMA_CONTEXT_LENGTH", "OLLAMA_MODELS"):
        os.environ.pop(key, None)
    os.environ.update(env)

    storage = f"Google Drive ({dirs['models']})" if STORE_MODELS_IN_DRIVE else "Colab local NVMe (/root/.ollama/models)"
    log("OK", f"Model storage : {storage}")
    log("OK", f"Server profile: FlashAttn={env['OLLAMA_FLASH_ATTENTION'] == '1'} | KV={KV_CACHE_TYPE} | KeepAlive={KEEP_ALIVE_DURATION} | "
              f"Parallel={NUM_PARALLEL_REQUESTS} | MaxModels={MAX_LOADED_MODELS} | Context={context_label}")

    prev_env = None
    if STATE_FILE.exists():
        try:
            prev_env = json.loads(STATE_FILE.read_text(encoding="utf-8")).get("ollama_env")
        except Exception:
            prev_env = None
    if ollama_alive() and prev_env == env:
        log("OK", f"Ollama server already online with matching configuration at {OLLAMA_API} (restart skipped).")
        return env, version

    stop_existing_ollama()
    LOCAL_LOG_DIR.mkdir(parents=True, exist_ok=True)
    log_path = LOCAL_LOG_DIR / "ollama_server.log"
    with open(log_path, "a") as lf:
        proc = subprocess.Popen(["ollama", "serve"], stdout=lf, stderr=subprocess.STDOUT,
                                env=os.environ.copy(), start_new_session=True)
    for _ in range(40):
        if proc.poll() is not None:
            raise RuntimeSetupError(
                "Ollama Server Exited During Startup",
                f"ollama serve terminated with exit code {proc.returncode}.",
                [f"Inspect server log at {log_path}.", "Re-run Cell 1 or restart the Colab runtime."]
            )
        if ollama_alive():
            log("OK", f"Ollama server online at {OLLAMA_API}")
            return env, version
        time.sleep(1)
    raise RuntimeSetupError(
        "Ollama Server Unresponsive",
        "Port 11434 did not become ready within 40 seconds.",
        [f"Inspect log at {log_path}.", "Re-run Cell 1 or restart runtime."]
    )


def _collect_state_model_tags(data):
    """Extracts all recorded installed/active/session model tags from a state JSON dict."""
    tags = list(data.get("installed_models") or [])
    if data.get("active_model"):
        tags.append(data["active_model"])
    if isinstance(data.get("model_profiles"), dict):
        tags.extend(data["model_profiles"].keys())
    for item in (data.get("session_downloaded") or []) + (data.get("session_reused") or []):
        if isinstance(item, dict) and item.get("ollama_tag"):
            tags.append(item["ollama_tag"])
    return [normalize_tag(str(t)) for t in tags if t]


def load_sampling_overridden_models(dirs):
    """
    Tracks models that previously had custom or legacy preset sampling overrides written into their Modelfile.
    Migrates older state files containing legacy 'parameter_preset' (without 'sampling_overridden_models')
    by seeding recorded installed/active model tags so switching to 'Model Default (Native)' strips stale overrides.
    """
    overridden = set()
    candidates = [dirs["logs"] / "installed_models.json", STATE_FILE] if dirs else [STATE_FILE]
    for path in candidates:
        if path.exists():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                if not isinstance(data, dict):
                    continue
                has_tracked = "sampling_overridden_models" in data
                for t in data.get("sampling_overridden_models") or []:
                    if t:
                        overridden.add(normalize_tag(str(t)))
                legacy_preset = data.get("parameter_preset")
                prev_mode = data.get("parameter_mode") or legacy_preset or ""
                legacy_needs_migration = (
                    (not has_tracked)
                    and bool(legacy_preset)
                    and str(legacy_preset).strip() != "Model Default (Native)"
                )
                if legacy_needs_migration or (prev_mode and str(prev_mode).strip() != "Model Default (Native)"):
                    overridden.update(_collect_state_model_tags(data))
            except Exception:
                pass
    return overridden


def load_system_prompt_overridden_models(dirs):
    """Tracks models that previously had a non-empty SYSTEM_PROMPT injected by Cell 1."""
    overridden = set()
    candidates = [dirs["logs"] / "installed_models.json", STATE_FILE] if dirs else [STATE_FILE]
    for path in candidates:
        if path.exists():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                if not isinstance(data, dict):
                    continue
                has_tracked = "system_prompt_overridden_models" in data
                for t in data.get("system_prompt_overridden_models") or []:
                    if t:
                        overridden.add(normalize_tag(str(t)))
                if (not has_tracked) and bool(data.get("system_prompt_configured")):
                    overridden.update(_collect_state_model_tags(data))
            except Exception:
                pass
    return overridden


def run_model_manager(dirs, gpu, fixed_context, base_params, parameter_mode, thinking_mode):
    log_step(4, "Model Management & Inference Parameter Tuning")
    if parameter_mode == "Custom (Manual)":
        log("INFO", f"Parameter mode: {parameter_mode} | Thinking: {thinking_mode} "
                    f"(temp={base_params['temperature']}, top_p={base_params['top_p']}, "
                    f"top_k={base_params['top_k']}, min_p={base_params['min_p']}, "
                    f"repeat_penalty={base_params['repeat_penalty']}, repeat_last_n={base_params['repeat_last_n']}, "
                    f"presence_penalty={base_params['presence_penalty']}, frequency_penalty={base_params['frequency_penalty']})")
    else:
        log("INFO", f"Parameter mode: {parameter_mode} | Thinking: {thinking_mode} "
                    f"(runtime-only injection; sampling kept model-native / client-controlled)")

    for tag in [m.strip() for m in REMOVE_OLLAMA_MODELS.split(",") if m.strip()]:
        res = subprocess.run(["ollama", "rm", tag], capture_output=True, text=True)
        if res.returncode == 0:
            log("OK", f"Removed model: {tag}")
        else:
            log("WARN", f"Failed to remove '{tag}': {(res.stderr or res.stdout).strip()}")

    hf_token = read_secret_or_input(HF_TOKEN_INPUT, "HF_TOKEN")
    if hf_token:
        os.environ["HF_TOKEN"] = hf_token
        os.environ["HUGGING_FACE_HUB_TOKEN"] = hf_token
        log("OK", "HF_TOKEN active (public & gated repositories supported).")
    else:
        log("INFO", "Running without HF_TOKEN (public repositories only).")
    os.environ["HF_XET_HIGH_PERFORMANCE"] = "1"
    log("INFO", f"Available disk space: {fmt_bytes(free_disk_bytes())}")

    queue = [m.strip() for m in DOWNLOAD_MODELS.split(",") if m.strip()]
    alias = MODEL_ALIAS.strip() if len(queue) == 1 else ""
    if MODEL_ALIAS.strip() and len(queue) > 1:
        log("WARN", "MODEL_ALIAS ignored because multiple models are queued.")

    downloaded, reused, failed, profiles, processed, inspected_sections = [], [], [], {}, set(), []
    gpu_vram_bytes = gpu.get("vram_total_bytes", 0)
    installed_names = installed_model_names()
    source_map = load_source_tag_map(dirs)
    overridden_models = load_sampling_overridden_models(dirs)
    sys_overridden_models = load_system_prompt_overridden_models(dirs)
    is_custom_mode = (parameter_mode == "Custom (Manual)")
    has_sys_prompt = bool(SYSTEM_PROMPT.strip())

    if INSPECT_HF_QUANTIZATIONS:
        log("INFO", "INSPECT_HF_QUANTIZATIONS enabled: listing available quantizations in Hugging Face repositories without downloading.")
        if not queue:
            log("WARN", "Enter one or more Hugging Face repository URLs in DOWNLOAD_MODELS to inspect available quantizations.")
        for raw in queue:
            parsed = parse_model_input(raw)
            if parsed and parsed.get("repo_id"):
                rows = inspect_hf_repo_quantizations(
                    parsed["repo_id"], hf_token, gpu_vram_bytes=gpu_vram_bytes, revision=parsed.get("revision")
                )
                inspected_sections.append((f"Available Quantizations: {parsed['repo_id']}", rows))
            else:
                log("WARN", f"Skipped '{raw}': not a Hugging Face repository link.")
        shutil.rmtree(TEMP_CACHE_DIR, ignore_errors=True)
        return downloaded, reused, failed, profiles, inspected_sections, source_map, overridden_models, sys_overridden_models

    if not queue:
        log("INFO", "No new models queued for download.")
    for raw in queue:
        tag, was_reused = acquire_model(
            raw, alias, hf_token, dirs, gpu_vram_bytes=gpu_vram_bytes,
            installed_names=installed_names, source_map=source_map
        )
        if not tag:
            failed.append(raw)
            continue
        norm_in = normalize_tag(tag)
        should_strip = (not is_custom_mode) and (norm_in in overridden_models)
        should_strip_sys = (not has_sys_prompt) and (norm_in in sys_overridden_models)
        final_tag, num_ctx, native_ctx, info = apply_inference_parameters(
            tag, fixed_context, base_params,
            gpu_vram_bytes=gpu_vram_bytes,
            strip_sampling=should_strip,
            strip_system=should_strip_sys
        )
        if APPLY_INFERENCE_PARAMETERS:
            if is_custom_mode:
                overridden_models.add(normalize_tag(final_tag))
            else:
                overridden_models.discard(norm_in)
                overridden_models.discard(normalize_tag(final_tag))
            if has_sys_prompt:
                sys_overridden_models.add(normalize_tag(final_tag))
            else:
                sys_overridden_models.discard(norm_in)
                sys_overridden_models.discard(normalize_tag(final_tag))
        profiles[final_tag] = {"num_ctx": num_ctx, "native_ctx": native_ctx, "show_info": info}
        processed.update({normalize_tag(final_tag), norm_in})
        if not match_installed_tag(final_tag, installed_names):
            installed_names.append(final_tag)
        src_key = normalize_source_key(raw)
        if src_key:
            source_map[src_key] = final_tag
        entry = {"source": raw, "ollama_tag": final_tag}
        if was_reused:
            reused.append(entry)
        else:
            downloaded.append(entry)
        log("OK", f"Ready: {final_tag}")

    if APPLY_INFERENCE_PARAMETERS and APPLY_TO_INSTALLED_MODELS:
        others = [m for m in installed_model_names() if normalize_tag(m) not in processed]
        if others:
            print()
            log("TUNE", f"Applying updated parameters to {len(others)} installed model(s) ...")
            for tag in others:
                norm_in = normalize_tag(tag)
                should_strip = (not is_custom_mode) and (norm_in in overridden_models)
                should_strip_sys = (not has_sys_prompt) and (norm_in in sys_overridden_models)
                final_tag, num_ctx, native_ctx, info = apply_inference_parameters(
                    tag, fixed_context, base_params,
                    gpu_vram_bytes=gpu_vram_bytes,
                    strip_sampling=should_strip,
                    strip_system=should_strip_sys
                )
                if is_custom_mode:
                    overridden_models.add(normalize_tag(final_tag))
                else:
                    overridden_models.discard(norm_in)
                    overridden_models.discard(normalize_tag(final_tag))
                if has_sys_prompt:
                    sys_overridden_models.add(normalize_tag(final_tag))
                else:
                    sys_overridden_models.discard(norm_in)
                    sys_overridden_models.discard(normalize_tag(final_tag))
                profiles[final_tag] = {"num_ctx": num_ctx, "native_ctx": native_ctx, "show_info": info}
                processed.update({normalize_tag(final_tag), norm_in})

    shutil.rmtree(TEMP_CACHE_DIR, ignore_errors=True)
    return downloaded, reused, failed, profiles, inspected_sections, source_map, overridden_models, sys_overridden_models


def collect_model_inventory(profiles, gpu):
    inventory = []
    for m in fetch_installed_models():
        name = m.get("name") or m.get("model")
        prof = profiles.get(name) or profiles.get(normalize_tag(name))
        if prof is None:
            info = show_model(name)
            prof = {"num_ctx": current_num_ctx_from_show(info), "native_ctx": native_context_from_show(info), "show_info": info}
        details = m.get("details") or {}
        size = int(m.get("size", 0))
        fit = analyze_vram_fit(
            size, prof.get("show_info") or {}, prof.get("num_ctx"), prof.get("native_ctx"),
            gpu.get("vram_total_bytes", 0), KV_CACHE_TYPE, NUM_PARALLEL_REQUESTS
        )
        inventory.append({
            "name": name,
            "size": size,
            "params": details.get("parameter_size", ""),
            "quant": details.get("quantization_level", ""),
            "num_ctx": prof.get("num_ctx"),
            "native_ctx": prof.get("native_ctx"),
            "vram_fit": fit
        })
    return inventory


def save_state_and_report(dirs, ollama_env, ollama_version, gpu, fixed_context, context_label, base_params, parameter_mode, thinking_mode, downloaded, reused, failed, profiles, inspected_sections=None, source_map=None, overridden_models=None, sys_overridden_models=None):
    log_step(5, "VRAM Analysis, Preload & State Synchronization")
    inventory = collect_model_inventory(profiles, gpu)
    names = [m["name"] for m in inventory]

    previous = {}
    if STATE_FILE.exists():
        try:
            previous = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            previous = {}
    session_targets = list(downloaded) + list(reused)
    last_target = session_targets[-1]["ollama_tag"] if session_targets else ""
    matched_target = match_installed_tag(last_target, names) if last_target else None
    if matched_target:
        active_model = matched_target
    elif previous.get("active_model") in names:
        active_model = previous["active_model"]
    else:
        active_model = names[0] if names else ""
    os.environ["ACTIVE_OLLAMA_MODEL"] = active_model

    pruned_source_map = {}
    for src_k, mapped_tag in (source_map or {}).items():
        matched = match_installed_tag(mapped_tag, names)
        if matched:
            pruned_source_map[src_k] = matched

    norm_installed = {normalize_tag(n) for n in names}
    pruned_overridden = sorted(t for t in (overridden_models or set()) if normalize_tag(t) in norm_installed)
    pruned_sys_overridden = sorted(t for t in (sys_overridden_models or set()) if normalize_tag(t) in norm_installed)

    context_mode = "auto_fit_vram" if fixed_context == "auto" else ("default" if fixed_context is None else "fixed")
    state = {
        "app": APP_NAME,
        "updated_at": datetime.now().isoformat(),
        "drive_workspace": str(dirs["base"]),
        "gpu": gpu,
        "ollama_env": ollama_env,
        "ollama_version": ollama_version,
        "context_mode": context_mode,
        "default_context_length": fixed_context,
        "parameter_mode": parameter_mode,
        "thinking_mode": thinking_mode,
        "sampling_overridden_models": pruned_overridden,
        "system_prompt_overridden_models": pruned_sys_overridden,
        "inference_parameters": base_params,
        "system_prompt_configured": bool(SYSTEM_PROMPT.strip()),
        "active_model": active_model,
        "warmup": None,
        "installed_models": names,
        "source_tag_map": pruned_source_map,
        "model_profiles": {
            m["name"]: {k: v for k, v in m.items() if k != "vram_fit"} | {
                "vram_status": m["vram_fit"]["status"],
                "vram_est_bytes": m["vram_fit"]["total_est_bytes"],
                "kv_est_bytes": m["vram_fit"]["kv_bytes"],
                "hybrid_attention": m["vram_fit"].get("hybrid_attention", False)
            }
            for m in inventory
        },
        "session_downloaded": downloaded,
        "session_reused": reused,
        "session_failed": failed
    }
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")

    warmup = preload_model_to_vram(active_model) if active_model else None
    state["warmup"] = warmup
    state["updated_at"] = datetime.now().isoformat()
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")
    (dirs["logs"] / "installed_models.json").write_text(json.dumps(state, indent=2), encoding="utf-8")
    log("OK", f"State saved: {STATE_FILE}")
    gc.collect()

    offload = "Auto / Full GPU (-1)" if base_params["num_gpu"] == -1 else (
        "CPU Only (0)" if base_params["num_gpu"] == 0 else f"{base_params['num_gpu']} layers")
    max_out_str = "Unlimited (-1)" if base_params["num_predict"] == -1 else f"{fmt_ctx(base_params['num_predict'])} tokens"

    model_rows = []
    notes = ["Continue to Cell 2 to launch URL Tunnel, Open WebUI, LibreChat, or Dual Mode, or run Cell 3 for benchmarking and diagnostics."]
    for m in inventory:
        fit = m["vram_fit"]
        meta = " | ".join(x for x in (fmt_bytes(m["size"]), m["params"], m["quant"]) if x)
        ctx = f"context {fmt_ctx(m['num_ctx']) if m['num_ctx'] else 'server default'} / native {fmt_ctx(m['native_ctx'])}"
        kv_tag = f"KV {fmt_bytes(fit['kv_bytes'])}, hybrid" if fit.get("hybrid_attention") else f"KV {fmt_bytes(fit['kv_bytes'])}"
        est = f"est. VRAM {fmt_bytes(fit['total_est_bytes'])} ({kv_tag})"
        label = f"{m['name']} (default)" if m["name"] == active_model else m["name"]
        model_rows.append((label, {"text": f"{meta} | {ctx} | {est}", "badge": fit["badge"]}))
        if fit.get("recommendation"):
            notes.append(f"[{m['name']}] {fit['recommendation']}")
    if not model_rows:
        model_rows.append(("Status", ("No models installed", "warn")))

    if warmup and warmup.get("status") == "loaded":
        warmup_val = (f"READY ({warmup['gpu_pct']}% GPU, {warmup['elapsed_s']}s)", "ok" if warmup["gpu_pct"] >= 99 else "warn")
    elif warmup and warmup.get("status") == "failed":
        warmup_val = ("SKIPPED (loads on first request)", "warn")
    else:
        warmup_val = ("DISABLED", "info")

    session_rows = [
        ("Downloaded", ", ".join(d["ollama_tag"] for d in downloaded) or "-"),
    ]
    if reused:
        session_rows.append(("Already installed (skipped)", ", ".join(r["ollama_tag"] for r in reused)))
    session_rows.extend([
        ("Failed", (", ".join(failed), "fail") if failed else ("None", "ok")),
        ("VRAM preload", warmup_val)
    ])

    param_rows = [
        ("Parameter mode", parameter_mode),
        ("Thinking mode", thinking_mode),
        ("Modelfile injection", ("ENABLED", "ok") if APPLY_INFERENCE_PARAMETERS else ("DISABLED", "warn")),
        ("GPU offload / Batch / Threads", f"{offload} / {base_params['num_batch']} / {base_params['num_thread']} physical cores"),
        ("Max output tokens", max_out_str),
    ]
    if parameter_mode == "Custom (Manual)":
        param_rows.extend([
            ("Sampling", f"temperature={base_params['temperature']}  top_p={base_params['top_p']}  "
                         f"top_k={base_params['top_k']}  min_p={base_params['min_p']}"),
            ("Penalties", f"repeat_penalty={base_params['repeat_penalty']}  repeat_last_n={base_params['repeat_last_n']}  "
                          f"presence_penalty={base_params['presence_penalty']}  frequency_penalty={base_params['frequency_penalty']}")
        ])
    else:
        param_rows.append(("Sampling", "Model native / client-controlled (not overridden)"))
    param_rows.append(("Custom system prompt", f"Active ({len(SYSTEM_PROMPT.strip())} chars)" if SYSTEM_PROMPT.strip() else "Model default"))

    sections = [
        ("Server", [
            ("Status", ("ONLINE", "ok")),
            ("Local Ollama API", OLLAMA_API),
            ("Ollama version", ollama_version),
            ("GPU", f"{gpu['name']} | VRAM {gpu['vram_total']}"),
            ("Model storage", "Google Drive" if STORE_MODELS_IN_DRIVE else "Colab local NVMe"),
            ("Flash Attention / KV Cache", f"{'Enabled' if ollama_env.get('OLLAMA_FLASH_ATTENTION') == '1' else 'Disabled'} / {KV_CACHE_TYPE}"),
            ("Keep alive / Parallel / Max", f"{KEEP_ALIVE_DURATION} / {NUM_PARALLEL_REQUESTS} / {MAX_LOADED_MODELS}"),
            ("Context mode", context_label)
        ]),
        ("Inference Parameters", param_rows),
        (f"Installed Models ({len(inventory)})", model_rows),
        ("This Session", session_rows)
    ]
    if inspected_sections:
        sections.extend(inspected_sections)
        notes.insert(0, "INSPECT_HF_QUANTIZATIONS is enabled. Copy one of the hf.co/...:<quant> entries into DOWNLOAD_MODELS and turn off INSPECT_HF_QUANTIZATIONS to download.")
    if HF_TOKEN_INPUT.strip():
        notes.append("HF_TOKEN was entered directly in the form. For security, store it in Colab Secrets and clear this field before sharing.")
    render_report("Ollama Engine & Model Manager", f"Updated {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", sections, notes)


def main():
    fixed_context = resolve_fixed_context()
    base_params, parameter_mode = get_base_params()
    thinking_mode = resolve_thinking_mode()
    if fixed_context == "auto":
        context_label = "Auto (Fit VRAM)"
    elif fixed_context is None:
        context_label = "Default (model native)"
    else:
        context_label = f"Fixed {fmt_ctx(fixed_context)} tokens"

    dirs, gpu = setup_storage_and_gpu()
    activate_anti_disconnect(dirs["logs"])
    ollama_env, ollama_version = install_and_start_ollama(dirs, fixed_context, context_label)
    downloaded, reused, failed, profiles, inspected_sections, source_map, overridden_models, sys_overridden_models = run_model_manager(
        dirs, gpu, fixed_context, base_params, parameter_mode, thinking_mode
    )
    save_state_and_report(
        dirs, ollama_env, ollama_version, gpu, fixed_context, context_label,
        base_params, parameter_mode, thinking_mode,
        downloaded, reused, failed, profiles, inspected_sections, source_map,
        overridden_models, sys_overridden_models
    )


try:
    main()
except RuntimeSetupError as err:
    render_report(
        err.title,
        "Cell 1 execution stopped due to a configuration or runtime error",
        [("Error Details", [("Status", ("FAILED", "fail")), ("Message", err.detail)])],
        notes=err.actions or ["Review Cell 1 form settings and run again."]
    )
