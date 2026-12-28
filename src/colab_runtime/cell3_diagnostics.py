#@title Cell 3 - Telemetry, Benchmark & Diagnostics (Optional) { display-mode: "form" }
#@markdown **Bamboysan LLM Runtime COLAB** | On-demand operations console: live service health, GPU temperature/utilization, VRAM vs CPU offload split (`/api/ps`), per-key API Gateway usage metrics, one-click inference benchmarking (TTFT & tok/s), and log inspection.

#@markdown ---
#@markdown ### 1. Inference Benchmark
#@markdown - `RUN_BENCHMARK`: Runs a non-timed warm-up request, then measures Time To First Token (first token / thinking vs first visible answer), prefill speed (`prompt tok/s`), and generation speed (`eval tok/s`) using the model's configured/native sampling parameters.
#@markdown - `BENCHMARK_MODEL`: Leave blank to automatically benchmark the active default model from Cell 1.
#@markdown - `BENCHMARK_TOKENS`: Maximum output tokens generated during the benchmark run.
#@markdown - `BENCHMARK_THINKING`: Controls thinking during the benchmark (`Auto (Follow Cell 1)` inherits Cell 1's `THINKING_MODE`).
RUN_BENCHMARK = True #@param {type:"boolean"}
BENCHMARK_MODEL = "" #@param {type:"string"}
BENCHMARK_TOKENS = 128 #@param {type:"slider", min:32, max:512, step:32}
BENCHMARK_THINKING = "Auto (Follow Cell 1)" #@param ["Auto (Follow Cell 1)", "Thinking ON", "Thinking OFF"]

#@markdown ---
#@markdown ### 2. Logs & Diagnostics Export
#@markdown - `SHOW_RECENT_LOGS`: Displays recent tail lines from active service logs below the report.
#@markdown - `EXPORT_DIAGNOSTICS_REPORT`: Saves a sanitized JSON diagnostics report (no credentials or API keys) to Google Drive (`logs/`).
SHOW_RECENT_LOGS = False #@param {type:"boolean"}
LOG_TAIL_LINES = 20 #@param {type:"slider", min:10, max:100, step:10}
EXPORT_DIAGNOSTICS_REPORT = False #@param {type:"boolean"}

import os
import json
import time
import shutil
import subprocess
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

APP_NAME = "Bamboysan LLM Runtime COLAB"
OLLAMA_API = "http://127.0.0.1:11434"
GATEWAY_API = "http://127.0.0.1:11435"
OPENWEBUI_API = "http://127.0.0.1:3000"
STATE_FILE = Path("/content/ollama_workspace_state.json")
LOCAL_LOG_DIR = Path("/content/runtime_logs")
VALID_HEALTH_CODES = (200, 204, 301, 302, 401)
BENCHMARK_PROMPT = (
    "Explain five concise, structured best practices for designing "
    "scalable, secure, and maintainable production APIs."
)


def fmt_bytes(num):
    num = float(num or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if num < 1024 or unit == "TB":
            return f"{int(num)} B" if unit == "B" else f"{num:.2f} {unit}"
        num /= 1024


def fmt_int(num):
    return f"{int(num or 0):,}"


def render_report(title, subtitle, sections, notes=None, code_blocks=None):
    """Renders a structured plain-text telemetry summary matching the native Colab theme."""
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


def http_json(url, timeout=4):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            if resp.status == 200:
                body = resp.read().decode("utf-8", errors="ignore")
                return json.loads(body) if body.strip() else {}
    except Exception:
        pass
    return None


def http_alive(url, timeout=4):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": APP_NAME, "ngrok-skip-browser-warning": "true"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status in VALID_HEALTH_CODES
    except urllib.error.HTTPError as e:
        return e.code in VALID_HEALTH_CODES
    except Exception:
        return False


def _fmt_gpu_metric(raw, suffix):
    val = (raw or "").strip()
    if not val or "N/A" in val.upper():
        return "-"
    return f"{val}{suffix}"


def collect_hardware():
    hw = {"gpu": "Not detected", "vram": "-", "gpu_util": "-", "gpu_temp": "-", "gpu_power": "-",
          "ram": "-", "cpu_load": "-", "disk_local": "-", "disk_drive": "-"}
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,memory.used,memory.total,utilization.gpu,temperature.gpu,power.draw",
             "--format=csv,noheader,nounits"], text=True
        ).strip().splitlines()[0].split(",")
        hw["gpu"] = out[0].strip()
        try:
            hw["vram"] = f"{float(out[1]) / 1024:.2f} / {float(out[2]) / 1024:.2f} GB"
        except Exception:
            hw["vram"] = "-"
        hw["gpu_util"] = _fmt_gpu_metric(out[3], "%")
        hw["gpu_temp"] = _fmt_gpu_metric(out[4], " C")
        hw["gpu_power"] = _fmt_gpu_metric(out[5], " W")
    except Exception:
        pass
    try:
        info = {}
        for line in Path("/proc/meminfo").read_text().splitlines():
            parts = line.split()
            if len(parts) >= 2:
                info[parts[0].rstrip(":")] = int(parts[1])
        total = info.get("MemTotal", 0) / 1048576
        used = total - info.get("MemAvailable", 0) / 1048576
        hw["ram"] = f"{used:.2f} / {total:.2f} GB"
    except Exception:
        pass
    try:
        load1, load5, load15 = os.getloadavg()
        hw["cpu_load"] = f"{load1:.2f} / {load5:.2f} / {load15:.2f} (1m/5m/15m)"
    except Exception:
        pass
    try:
        du = shutil.disk_usage("/content")
        hw["disk_local"] = f"used {fmt_bytes(du.used)} | free {fmt_bytes(du.free)} (total {fmt_bytes(du.total)})"
    except Exception:
        pass
    return hw


def collect_loaded_models():
    data = http_json(f"{OLLAMA_API}/api/ps", timeout=5)
    if not data:
        return []
    out = []
    for m in data.get("models", []):
        size = int(m.get("size", 0))
        vram = int(m.get("size_vram", 0))
        cpu = max(0, size - vram)
        gpu_pct = round((vram / size) * 100, 1) if size > 0 else 0.0
        out.append({
            "name": m.get("name") or m.get("model"),
            "size": size, "size_vram": vram, "size_cpu": cpu, "gpu_pct": gpu_pct,
            "context_length": m.get("context_length"),
            "expires_at": m.get("expires_at", "")
        })
    return out


def resolve_benchmark_think(thinking_setting=None, state_thinking_mode=None):
    """Resolves (think_bool_or_none, display_label) for Cell 3 benchmark execution."""
    setting = str(thinking_setting if thinking_setting is not None else BENCHMARK_THINKING).strip()
    low = setting.lower()
    if "thinking on" in low or low in ("on", "true"):
        return True, "Thinking ON"
    if "thinking off" in low or low in ("off", "false"):
        return False, "Thinking OFF"
    state_low = str(state_thinking_mode or "").strip().lower()
    if "thinking on" in state_low:
        return True, "Thinking ON (from Cell 1)"
    if "thinking off" in state_low:
        return False, "Thinking OFF (from Cell 1)"
    return None, "Auto (Model Default)"


class _InlineThinkParser:
    """Separates inline <think>...</think> tags emitted inside response chunks cleanly across stream boundaries."""
    OPEN_TAG = "<think>"
    CLOSE_TAG = "</think>"

    def __init__(self):
        self.in_think = False
        self.saw_think_block = False
        self.answer_started = False
        self.buf = ""

    @staticmethod
    def _partial_tag_len(text, tag):
        max_k = min(len(text), len(tag) - 1)
        for k in range(max_k, 0, -1):
            if text.endswith(tag[:k]):
                return k
        return 0

    def feed(self, chunk):
        if not chunk:
            return "", ""
        self.buf += chunk
        think_parts, ans_parts = [], []
        while self.buf:
            if self.in_think:
                idx = self.buf.find(self.CLOSE_TAG)
                if idx != -1:
                    if idx > 0:
                        think_parts.append(self.buf[:idx])
                    self.buf = self.buf[idx + len(self.CLOSE_TAG):]
                    self.in_think = False
                    continue
                hold = self._partial_tag_len(self.buf, self.CLOSE_TAG)
                emit = self.buf[:-hold] if hold else self.buf
                if emit:
                    think_parts.append(emit)
                self.buf = self.buf[-hold:] if hold else ""
                break
            else:
                idx = self.buf.find(self.OPEN_TAG)
                if idx != -1:
                    before = self.buf[:idx]
                    if before:
                        if not self.answer_started and self.saw_think_block:
                            before = before.lstrip()
                        if before:
                            self.answer_started = True
                            ans_parts.append(before)
                    self.buf = self.buf[idx + len(self.OPEN_TAG):]
                    self.in_think = True
                    self.saw_think_block = True
                    continue
                hold = self._partial_tag_len(self.buf, self.OPEN_TAG)
                emit = self.buf[:-hold] if hold else self.buf
                if emit:
                    if not self.answer_started and self.saw_think_block:
                        emit = emit.lstrip()
                    if emit:
                        self.answer_started = True
                        ans_parts.append(emit)
                self.buf = self.buf[-hold:] if hold else ""
                break
        return "".join(think_parts), "".join(ans_parts)

    def flush(self):
        if not self.buf:
            return "", ""
        rem = self.buf
        self.buf = ""
        if self.in_think:
            return rem, ""
        if not self.answer_started and self.saw_think_block:
            rem = rem.lstrip()
        if rem:
            self.answer_started = True
        return "", rem


def run_benchmark(model_tag, max_tokens, thinking_setting=None, state_thinking_mode=None):
    """
    Runs a non-timed warm-up request followed by a streaming /api/generate benchmark.
    Evaluates the model with its configured/native sampling (no forced temperature=0.0),
    tracks dual TTFT across both Ollama 'thinking' fields and inline <think>...</think>
    response blocks, and detects Ollama queue wait time under concurrent load.
    """
    think_flag, think_label = resolve_benchmark_think(thinking_setting, state_thinking_mode)
    print(f"[BENCHMARK] Warming up and testing model '{model_tag}' (max {max_tokens} tokens | {think_label}) ...", flush=True)

    # Step 1: Non-timed warm-up to eliminate cold KV/CUDA allocation spikes from TTFT
    warmup_ms = None
    try:
        warmup_payload = json.dumps({
            "model": model_tag,
            "prompt": "Hi",
            "stream": False,
            "keep_alive": -1,
            "options": {"num_predict": 1}
        }).encode("utf-8")
        w_req = urllib.request.Request(
            f"{OLLAMA_API}/api/generate", data=warmup_payload,
            headers={"Content-Type": "application/json"}, method="POST"
        )
        t_warm = time.perf_counter()
        with urllib.request.urlopen(w_req, timeout=300) as w_resp:
            w_resp.read()
        warmup_ms = round((time.perf_counter() - t_warm) * 1000, 1)
    except Exception:
        warmup_ms = None

    def _stream_once(include_think):
        body = {
            "model": model_tag,
            "prompt": BENCHMARK_PROMPT,
            "stream": True,
            "options": {"num_predict": int(max_tokens)}
        }
        if include_think and think_flag is not None:
            body["think"] = think_flag
        req = urllib.request.Request(
            f"{OLLAMA_API}/api/generate", data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST"
        )
        t_start = time.perf_counter()
        ttft_first_s = None
        ttft_thinking_s = None
        ttft_answer_s = None
        thinking_chars = 0
        answer_chars = 0
        parser = _InlineThinkParser()
        final_event = {}
        with urllib.request.urlopen(req, timeout=300) as resp:
            for raw in resp:
                line = raw.decode("utf-8", errors="ignore").strip()
                if not line:
                    continue
                ev = json.loads(line)
                if ev.get("error"):
                    return {"ok": False, "model": model_tag, "error": str(ev["error"])}
                now_elapsed = time.perf_counter() - t_start
                t_chunk = ev.get("thinking") or ""
                r_chunk = ev.get("response") or ""
                inline_t, inline_a = parser.feed(r_chunk)
                all_t = t_chunk + inline_t
                if all_t:
                    thinking_chars += len(all_t)
                    if ttft_thinking_s is None:
                        ttft_thinking_s = now_elapsed
                    if ttft_first_s is None:
                        ttft_first_s = now_elapsed
                if inline_a:
                    answer_chars += len(inline_a)
                    if ttft_answer_s is None:
                        ttft_answer_s = now_elapsed
                    if ttft_first_s is None:
                        ttft_first_s = now_elapsed
                if ev.get("done"):
                    fl_t, fl_a = parser.flush()
                    if fl_t:
                        thinking_chars += len(fl_t)
                        if ttft_thinking_s is None:
                            ttft_thinking_s = now_elapsed
                        if ttft_first_s is None:
                            ttft_first_s = now_elapsed
                    if fl_a:
                        answer_chars += len(fl_a)
                        if ttft_answer_s is None:
                            ttft_answer_s = now_elapsed
                        if ttft_first_s is None:
                            ttft_first_s = now_elapsed
                    final_event = ev
                    break
        wall_s = time.perf_counter() - t_start
        return {
            "ok": True,
            "wall_s": wall_s,
            "ttft_first_s": ttft_first_s,
            "ttft_thinking_s": ttft_thinking_s,
            "ttft_answer_s": ttft_answer_s,
            "thinking_chars": thinking_chars,
            "answer_chars": answer_chars,
            "final_event": final_event
        }

    try:
        res = _stream_once(include_think=(think_flag is not None))
    except urllib.error.HTTPError as e:
        if e.code == 400 and think_flag is not None:
            try:
                res = _stream_once(include_think=False)
                think_label = f"{think_label} (fallback: unsupported by model)"
            except Exception as retry_err:
                return {"ok": False, "model": model_tag, "error": str(retry_err)}
        else:
            return {"ok": False, "model": model_tag, "error": str(e)}
    except Exception as e:
        return {"ok": False, "model": model_tag, "error": str(e)}

    if not res.get("ok"):
        return res

    final_event = res.get("final_event") or {}
    if not final_event:
        return {"ok": False, "model": model_tag, "error": "Benchmark stream ended without completion status."}

    wall_s = res["wall_s"]
    ttft_first_s = res["ttft_first_s"] if res["ttft_first_s"] is not None else wall_s
    ttft_first_ms = round(ttft_first_s * 1000, 1)
    ttft_thinking_ms = round(res["ttft_thinking_s"] * 1000, 1) if res["ttft_thinking_s"] is not None else None
    ttft_answer_ms = round(res["ttft_answer_s"] * 1000, 1) if res["ttft_answer_s"] is not None else None
    thinking_chars = res["thinking_chars"]
    answer_chars = res["answer_chars"]
    thinking_exhausted = (thinking_chars > 0 and answer_chars == 0)

    p_cnt = int(final_event.get("prompt_eval_count") or 0)
    p_ns = int(final_event.get("prompt_eval_duration") or 0)
    e_cnt = int(final_event.get("eval_count") or 0)
    e_ns = int(final_event.get("eval_duration") or 0)
    load_ns = int(final_event.get("load_duration") or 0)

    load_s = load_ns / 1e9
    prompt_s = p_ns / 1e9
    eval_s = e_ns / 1e9
    compute_s = load_s + prompt_s + eval_s
    queue_wait_s = 0.0
    if compute_s > 0:
        wall_excess = max(0.0, wall_s - compute_s)
        ttft_excess = max(0.0, ttft_first_s - (load_s + prompt_s))
        queue_wait_s = min(wall_excess, ttft_excess)
    queue_wait_ms = round(queue_wait_s * 1000, 1)
    concurrent_load = queue_wait_ms >= 1000.0
    compute_ttft_ms = round(max(0.0, ttft_first_ms - queue_wait_ms), 1)

    prefill_tps = round(p_cnt / prompt_s, 2) if p_ns > 0 else 0.0
    eval_tps = round(e_cnt / eval_s, 2) if e_ns > 0 else 0.0
    ans_str = f"{ttft_answer_ms} ms" if ttft_answer_ms is not None else "exhausted in thinking"
    q_tag = f" | Queue wait {queue_wait_ms} ms" if concurrent_load else ""
    print(f"  [OK] Completed: TTFT first {ttft_first_ms} ms | TTFT answer {ans_str}{q_tag} | Prefill {prefill_tps} tok/s | Generation {eval_tps} tok/s", flush=True)
    return {
        "ok": True,
        "model": model_tag,
        "thinking_mode": think_label,
        "warmup_ms": warmup_ms,
        "ttft_ms": ttft_first_ms,
        "ttft_first_ms": ttft_first_ms,
        "ttft_thinking_ms": ttft_thinking_ms,
        "ttft_answer_ms": ttft_answer_ms,
        "queue_wait_ms": queue_wait_ms,
        "compute_ttft_ms": compute_ttft_ms,
        "concurrent_load": concurrent_load,
        "thinking_chars": thinking_chars,
        "answer_chars": answer_chars,
        "thinking_exhausted": thinking_exhausted,
        "load_ms": round(load_ns / 1e6, 1),
        "prompt_tokens": p_cnt,
        "prompt_tps": prefill_tps,
        "prefill_tps": prefill_tps,
        "eval_tokens": e_cnt,
        "eval_tps": eval_tps,
        "total_s": round(wall_s, 2)
    }


def read_tail(path, lines):
    try:
        content = Path(path).read_text(encoding="utf-8", errors="ignore").splitlines()
        return "\n".join(content[-lines:]) if content else "(log is empty)"
    except Exception:
        return "(log file not found)"


def run_telemetry():
    state = {}
    if STATE_FILE.exists():
        try:
            state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            state = {}
    base_dir = Path(state.get("drive_workspace") or os.environ.get("WORKSPACE_DIR", "/content/drive/MyDrive/AI_LLM_Workspace"))
    logs_dir = base_dir / "logs"

    ollama_up = http_alive(OLLAMA_API)
    tags_data = http_json(f"{OLLAMA_API}/api/tags") if ollama_up else None
    installed = [m.get("name") or m.get("model") for m in (tags_data or {}).get("models", [])]

    active_svc = {}
    svc_file = logs_dir / "active_service.json"
    if svc_file.exists():
        try:
            active_svc = json.loads(svc_file.read_text(encoding="utf-8"))
        except Exception:
            active_svc = {}

    gw_health = http_json(f"{GATEWAY_API}/healthz")
    ow_up = http_alive(f"{OPENWEBUI_API}/health")
    gw_metrics = http_json(f"{GATEWAY_API}/metrics")
    if gw_metrics is None and (logs_dir / "gateway_usage.json").exists():
        try:
            gw_metrics = json.loads((logs_dir / "gateway_usage.json").read_text(encoding="utf-8"))
        except Exception:
            gw_metrics = None

    ow_backup_info = {}
    if (logs_dir / "openwebui_backup_status.json").exists():
        try:
            ow_backup_info = json.loads((logs_dir / "openwebui_backup_status.json").read_text(encoding="utf-8"))
        except Exception:
            ow_backup_info = {}

    state_thinking = state.get("thinking_mode") or "Auto (Model Default)"
    bench = None
    if RUN_BENCHMARK and ollama_up:
        target_model = BENCHMARK_MODEL.strip() or state.get("active_model") or (installed[0] if installed else "")
        if target_model:
            bench = run_benchmark(target_model, BENCHMARK_TOKENS, BENCHMARK_THINKING, state_thinking)
        else:
            bench = {"ok": False, "model": "-", "error": "No models installed yet. Download a model in Cell 1."}

    hw = collect_hardware()
    if base_dir.exists():
        try:
            du = shutil.disk_usage(base_dir)
            hw["disk_drive"] = f"free {fmt_bytes(du.free)} (total {fmt_bytes(du.total)})"
        except Exception:
            pass
    loaded_models = collect_loaded_models() if ollama_up else []

    param_mode_display = state.get("parameter_mode") or state.get("parameter_preset") or "-"
    active_thinking = (gw_health or {}).get("thinking_mode") or state_thinking
    svc_rows = [
        ("Ollama server", ("ONLINE", "ok") if ollama_up else ("OFFLINE", "fail")),
        ("Cell 1 parameter mode", param_mode_display),
        ("Thinking mode", active_thinking),
        ("Ollama / Installed models", f"{state.get('ollama_version', '-')} | {len(installed)} model(s)"),
        ("API Gateway (port 11435)", (f"ONLINE (limit {gw_health.get('rate_limit_rpm', 0)} rpm)", "ok") if gw_health else ("INACTIVE", "info")),
        ("Open WebUI (port 3000)", ("ONLINE", "ok") if ow_up else ("INACTIVE", "info"))
    ]
    if active_svc.get("dual_mode"):
        svc_rows.append(("Active mode", ("DUAL MODE (API + Open WebUI)", "ok")))
    if active_svc.get("endpoints"):
        default_probe = "/health" if active_svc.get("service") == "OPENWEBUI" else ("/healthz" if gw_health else "/v1/models")
        for name, info in active_svc["endpoints"].items():
            url = info.get("url", "-")
            ep_probe = info.get("check_path") or ("/health" if info.get("role") == "webui" else ("/healthz" if info.get("role") == "api" else default_probe))
            if url.startswith("https://"):
                live = http_alive(url.rstrip("/") + ep_probe)
                svc_rows.append((f"{name} tunnel", {
                    "text": url,
                    "badge": ("LIVE", "ok") if live else ("CHECK", "warn")
                }))
            else:
                svc_rows.append((f"{name} tunnel", url))
        svc_rows.append(("Tunnel Watchdog", ("ACTIVE", "ok") if active_svc.get("watchdog") else ("INACTIVE", "info")))
    if ow_backup_info:
        svc_rows.append(("Latest Open WebUI backup",
                         f"{ow_backup_info.get('updated_at', '-')} ({fmt_bytes(ow_backup_info.get('primary_size_bytes', 0))}, "
                         f"{ow_backup_info.get('generations', 1)} gen)"))

    hw_rows = [
        ("GPU", hw["gpu"]),
        ("GPU VRAM", hw["vram"]),
        ("GPU Util / Temp / Power", f"{hw['gpu_util']}  |  {hw['gpu_temp']}  |  {hw['gpu_power']}"),
        ("System RAM", hw["ram"]),
        ("CPU Load Average", hw["cpu_load"]),
        ("Local NVMe Disk", hw["disk_local"]),
        ("Google Drive Workspace", hw["disk_drive"])
    ]

    vram_rows = []
    for m in loaded_models:
        split = f"{m['gpu_pct']}% GPU" if m["size_cpu"] == 0 else f"{m['gpu_pct']}% GPU / {round(100 - m['gpu_pct'], 1)}% CPU"
        badge = ("100% GPU", "ok") if m["gpu_pct"] >= 99 else ("HYBRID", "warn")
        ctx_str = f" | context {fmt_int(m['context_length'])}" if m.get("context_length") else ""
        vram_rows.append((m["name"], {
            "text": f"VRAM {fmt_bytes(m['size_vram'])} / total {fmt_bytes(m['size'])} ({split}){ctx_str}",
            "badge": badge
        }))
    if not vram_rows:
        vram_rows.append(("VRAM status", ("No models currently resident in VRAM", "info")))

    sections = [
        ("Service Health", svc_rows),
        ("Hardware & Storage", hw_rows),
        (f"Models Resident in VRAM ({len(loaded_models)})", vram_rows)
    ]

    notes = []
    if bench is not None:
        if bench.get("ok"):
            speed_badge = ("FAST", "ok") if bench["eval_tps"] >= 30 else (("MODERATE", "info") if bench["eval_tps"] >= 12 else ("SLOW", "warn"))
            warmup_str = f"{bench['warmup_ms']} ms" if bench.get("warmup_ms") is not None else "skipped"
            if bench.get("ttft_thinking_ms") is not None:
                ttft_first_str = f"{bench['ttft_first_ms']} ms (thinking at {bench['ttft_thinking_ms']} ms | load: {bench['load_ms']} ms)"
            else:
                ttft_first_str = f"{bench['ttft_first_ms']} ms (direct output | load: {bench['load_ms']} ms)"
            if bench.get("ttft_answer_ms") is not None:
                ttft_ans_val = f"{bench['ttft_answer_ms']} ms (answer {fmt_int(bench['answer_chars'])} chars, thinking {fmt_int(bench['thinking_chars'])} chars)"
            else:
                ttft_ans_val = {
                    "text": f"Not reached within {BENCHMARK_TOKENS} token budget ({fmt_int(bench['thinking_chars'])} thinking chars)",
                    "badge": ("THINKING BUDGET EXHAUSTED", "warn")
                }
            bench_rows = [
                ("Tested model", bench["model"]),
                ("Benchmark thinking mode", bench.get("thinking_mode", "-")),
                ("Warm-up latency", warmup_str),
                ("Generation speed", {"text": f"{bench['eval_tps']} tokens/sec", "badge": speed_badge}),
                ("Prefill speed (prompt)", f"{bench['prefill_tps']} tokens/sec ({bench['prompt_tokens']} tokens)"),
                ("TTFT (First Token / Thinking)", ttft_first_str),
                ("TTFT (First Answer)", ttft_ans_val),
                ("Total output / Elapsed", f"{bench['eval_tokens']} tokens in {bench['total_s']}s")
            ]
            if bench.get("concurrent_load"):
                bench_rows.insert(7, (
                    "Queue wait (concurrent load)",
                    {
                        "text": f"{bench['queue_wait_ms']} ms (est. pure prefill+load TTFT: {bench['compute_ttft_ms']} ms)",
                        "badge": ("CONCURRENT LOAD", "warn")
                    }
                ))
                notes.append(
                    f"Benchmark waited {round(bench['queue_wait_ms'] / 1000.0, 2)}s in Ollama's queue behind another active request. "
                    "Pause concurrent Web UI/API traffic to measure idle TTFT."
                )
            if bench.get("thinking_exhausted"):
                notes.append("Entire BENCHMARK_TOKENS budget was consumed inside thinking without reaching a final answer. Increase BENCHMARK_TOKENS or set BENCHMARK_THINKING to Thinking OFF.")
        else:
            bench_rows = [("Status", ("FAILED", "fail")), ("Detail", bench.get("error", "-"))]
        sections.append(("Inference Benchmark Results", bench_rows))

    has_disconnects = False
    if gw_metrics and gw_metrics.get("keys"):
        metric_rows = []
        ordered_keys = sorted(gw_metrics["keys"].items(), key=lambda kv: (kv[0] != "webui-internal", kv[0]))
        for kid, stats in ordered_keys:
            rl_429 = stats.get("rate_limited_429", stats.get("rate_limited", 0))
            err_4xx = stats.get("err_4xx", 0)
            err_5xx = stats.get("err_5xx", 0)
            err_disc = stats.get("err_disconnect", 0)
            if int(err_disc or 0) > 0:
                has_disconnects = True
            rl_str = "429:exempt" if kid == "webui-internal" else f"429:{fmt_int(rl_429)}"
            summary = (
                f"req {fmt_int(stats.get('requests'))} | "
                f"err {fmt_int(stats.get('errors'))} "
                f"(4xx:{fmt_int(err_4xx)} 5xx:{fmt_int(err_5xx)} disc/499:{fmt_int(err_disc)}) | "
                f"{rl_str} | "
                f"tokens in/out {fmt_int(stats.get('prompt_tokens'))}/{fmt_int(stats.get('completion_tokens'))} | "
                f"avg {stats.get('avg_latency_s', 0)}s"
            )
            metric_rows.append((kid, summary))
        sections.append(("API Gateway Usage Metrics", metric_rows))

    if has_disconnects:
        notes.append("Gateway recorded disc/499 disconnects. Over Cloudflare / TryCloudflare tunnels, enable stream: true in clients to prevent ~100s idle timeouts during long thinking chains.")
    code_blocks = []
    if SHOW_RECENT_LOGS:
        def _resolve_log(filename):
            local_p = LOCAL_LOG_DIR / filename
            return local_p if local_p.exists() else (logs_dir / filename)

        log_candidates = [("Ollama Server Log", _resolve_log("ollama_server.log"))]
        gw_srv_log = _resolve_log("gateway_server.log")
        if gw_health or gw_srv_log.exists():
            log_candidates.append(("API Gateway Log", gw_srv_log))
            gw_acc_log = _resolve_log("gateway_access.log")
            if gw_acc_log.exists():
                log_candidates.append(("API Gateway Access Log", gw_acc_log))
        if LOCAL_LOG_DIR.exists():
            for cf_log in sorted(list(LOCAL_LOG_DIR.glob("cloudflared_*.log")) + list(LOCAL_LOG_DIR.glob("localhost_run_*.log"))):
                log_candidates.append((f"Log {cf_log.name}", cf_log))
        if (logs_dir / "tunnel_watchdog.log").exists():
            log_candidates.append(("Tunnel Watchdog Log", logs_dir / "tunnel_watchdog.log"))
        ow_srv_log = _resolve_log("openwebui_server.log")
        if ow_up or ow_srv_log.exists():
            log_candidates.append(("Open WebUI Server Log", ow_srv_log))
        for label, path in log_candidates:
            if path.exists():
                code_blocks.append((f"{label} (last {LOG_TAIL_LINES} lines)", read_tail(path, int(LOG_TAIL_LINES))))

    if EXPORT_DIAGNOSTICS_REPORT and logs_dir.exists():
        diag_path = logs_dir / f"diagnostics_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        diag_payload = {
            "app": APP_NAME,
            "generated_at": datetime.now().isoformat(),
            "ollama_online": ollama_up,
            "installed_models": installed,
            "loaded_models": loaded_models,
            "hardware": hw,
            "active_service": active_svc,
            "gateway_metrics": gw_metrics,
            "openwebui_backup": ow_backup_info,
            "benchmark": bench
        }
        diag_path.write_text(json.dumps(diag_payload, indent=2), encoding="utf-8")
        notes.append(f"Diagnostics report saved to Google Drive: {diag_path}")

    if any(m["gpu_pct"] < 99 for m in loaded_models):
        notes.append("Part of the model is offloaded to CPU (hybrid). For maximum throughput, switch KV_CACHE_TYPE to q8_0 or reduce context length in Cell 1.")

    render_report(
        "Telemetry, Benchmark & Diagnostics",
        f"Snapshot {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        sections, notes, code_blocks
    )


run_telemetry()
