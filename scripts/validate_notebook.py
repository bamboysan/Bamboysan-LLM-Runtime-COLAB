#!/usr/bin/env python3
"""Automated validation and unit test suite for Bamboysan_LLM_Runtime_COLAB.ipynb."""

import ast
import collections
import datetime
import hashlib
import hmac
import importlib.util
import io
import json
import shutil
import sys
import tempfile
import time
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NOTEBOOK_PATH = ROOT / "Bamboysan_LLM_Runtime_COLAB.ipynb"
BUILDER_PATH = ROOT / "scripts" / "build_notebook.py"


def exec_before_marker(src, marker):
    assert marker in src, f"Expected execution marker not found: {marker!r}"
    ns = {}
    exec(compile(src.split(marker)[0], "<cell>", "exec"), ns)
    return ns


def validate_colab_params(src, label):
    param_lines = [ln for ln in src.splitlines() if "#@param" in ln]
    assert param_lines, f"{label}: no #@param lines found"
    for ln in param_lines:
        code_part, param_part = ln.split("#@param", 1)
        assert "=" in code_part, f"{label}: malformed #@param assignment: {ln}"
        spec = param_part.strip()
        assert spec.startswith(("{", "[")), f"{label}: invalid #@param spec: {ln}"
    print(f"[PASS] {label}: {len(param_lines)} Colab #@param fields valid")


def main():
    assert NOTEBOOK_PATH.exists(), f"Notebook not found: {NOTEBOOK_PATH}"
    assert BUILDER_PATH.exists(), f"Bundler not found: {BUILDER_PATH}"
    spec = importlib.util.spec_from_file_location("build_notebook", BUILDER_PATH)
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    expected_nb_text = builder.build_notebook_text()
    actual_nb_text = NOTEBOOK_PATH.read_text(encoding="utf-8").replace("\r\n", "\n")
    assert actual_nb_text == expected_nb_text, (
        "Bamboysan_LLM_Runtime_COLAB.ipynb is out of sync with src/colab_runtime/. "
        "Run: python scripts/build_notebook.py"
    )
    print("[PASS] Build sync check: Bamboysan_LLM_Runtime_COLAB.ipynb matches src/colab_runtime/")

    nb = json.loads(actual_nb_text)
    cells = nb.get("cells", [])
    assert [c["cell_type"] for c in cells] == ["markdown", "code", "code", "code"], (
        f"Unexpected cell layout: {[c['cell_type'] for c in cells]}"
    )

    c0 = "".join(cells[0]["source"])
    c1 = "".join(cells[1]["source"])
    c2 = "".join(cells[2]["source"])
    c3 = "".join(cells[3]["source"])
    full_text = "\n".join((c0, c1, c2, c3))

    # 1. Pure ASCII / icon-free / markdown strikethrough check across notebook
    non_ascii = [(i, ch, hex(ord(ch))) for i, ch in enumerate(full_text) if ord(ch) > 127]
    assert not non_ascii, f"Non-ASCII characters detected in notebook: {non_ascii[:10]}"
    assert "<svg" not in full_text.lower(), "Inline SVG detected in notebook"
    for idx, cell in enumerate(cells):
        src_text = "".join(cell["source"])
        for ln_no, ln in enumerate(src_text.splitlines(), 1):
            is_md = cell["cell_type"] == "markdown" or ln.lstrip().startswith("#@markdown")
            if is_md and not ln.strip().startswith(("```", "~~~")):
                assert ln.count("~") < 2, f"Cell {idx} line {ln_no} has >=2 '~' (accidental GFM strikethrough): {ln}"
    print("[PASS] Strict icon-free / pure ASCII / no-strikethrough check passed")

    # 2. Forbidden legacy / version / blue-UI / stray-model / secret checks
    for forbidden in (
        "sillytavern", "danbooru", "wd-eva02", "PRESET_CATALOG",
        "KUANTISASI_DEFAULT_HF", "Default Model (Native / Tanpa Batas)",
        "PARAMETER_PRESETS", "PARAMETER_PRESET =", '"Coding Agent"', '"Chat Bot"',
        "qwen", "qwen3:8b", "qwen4", "llama3:latest", "deepseek", "mistral", "gemma",
        "ultronforge", "sc117", "bamboyid",
        "- Ollama API (OpenAI-Compatible)", "librechat", "mongodb",
        "v2.1", "v2.0", "APP_VERSION", "APP_BRAND", "/2.1",
        "render_panel", "display(HTML", "<style>", "import html",
        "raise SystemExit"
    ):
        assert forbidden.lower() not in full_text.lower(), f"Forbidden token found in notebook: {forbidden}"
    src_dir = ROOT / "src" / "colab_runtime"
    for src_file in sorted(src_dir.iterdir()):
        if src_file.is_file():
            src_body = src_file.read_text(encoding="utf-8").lower()
            for removed_token in ("librechat", "mongodb"):
                assert removed_token not in src_body, f"Forbidden token {removed_token!r} found in {src_file.name}"
    assert "Bamboysan LLM Runtime COLAB" in full_text
    assert "https://github.com/bamboysan/Bamboysan-LLM-Runtime-COLAB" in c0
    assert "img.shields.io/badge/GitHub-" in c0
    print("[PASS] Branding, GitHub badge link, no-version, no-HTML-UI, and forbidden-remnant checks passed")

    # 3. Clean metadata & outputs check
    for idx, cell in enumerate(cells[1:], 1):
        assert cell.get("outputs") == [], f"Cell {idx} should not contain committed outputs"
        assert cell.get("execution_count") is None, f"Cell {idx} execution_count should be null"
        assert "executionInfo" not in cell.get("metadata", {}), f"Cell {idx} contains personal executionInfo"
    print("[PASS] Notebook outputs and metadata are clean")

    # 4. Syntax check on Cell 1, Cell 2, Cell 3, and embedded GATEWAY_CODE
    ast.parse(c1)
    ast.parse(c2)
    ast.parse(c3)
    ns1 = exec_before_marker(c1, "\ntry:\n    main()")
    ns2 = exec_before_marker(c2, "\ntry:\n    run_service_launcher()")
    ns3 = exec_before_marker(c3, "\nrun_telemetry()")
    ast.parse(ns2["GATEWAY_CODE"])
    print("[PASS] Python AST syntax valid for Cell 1, Cell 2, Cell 3, and GATEWAY_CODE")

    # 5. Colab #@param syntax & beginner-first UX layout checks
    validate_colab_params(c1, "Cell 1")
    validate_colab_params(c2, "Cell 2")
    validate_colab_params(c3, "Cell 3")
    c2_param_count = len([ln for ln in c2.splitlines() if "#@param" in ln])
    assert c2_param_count == 18, f"Expected 18 #@param fields in Cell 2, got {c2_param_count}"
    assert c1.index("### 1. Models & Quick Setup") < c1.index("DOWNLOAD_MODELS =") < c1.index("### 2. Performance & Reasoning Mode")
    assert c1.index("### 2. Performance & Reasoning Mode") < c1.index("### 3. Custom Sampling Parameters") < c1.index("### 4. Storage, Server & Advanced Options")
    assert c1.index("DOWNLOAD_MODELS =") < c1.index("DRIVE_WORKSPACE =")
    assert (
        c2.index("### 1. Service Selection")
        < c2.index("SELECT_SERVICE =")
        < c2.index("### 2. Public Tunnel & Watchdog")
        < c2.index("TUNNEL_METHOD =")
        < c2.index("### 3. API Security & Rate Limiting")
        < c2.index("ENABLE_API_KEY_AUTH =")
        < c2.index("### 4. Open WebUI Settings")
        < c2.index("APP_TITLE =")
        < c2.index("ALLOW_PUBLIC_REGISTRATION =")
        < c2.index("### 5. Caching, Backup & Lifecycle")
        < c2.index("CACHE_BUILD_IN_DRIVE =")
    )
    print("[PASS] Beginner-first form UX ordering verified for Cell 1 and Cell 2 (5 sections, 18 params)")

    # 6. Cell 1 unit tests (PARAMETER_MODE, THINKING_MODE, hybrid KV cache, Auto Fit VRAM)
    assert ns1["DOWNLOAD_MODELS"] == "" and ns1["HF_TOKEN_INPUT"] == "" and ns1["MODEL_ALIAS"] == "" and ns1["REMOVE_OLLAMA_MODELS"] == ""
    assert ns1["DEFAULT_CONTEXT_LENGTH"] == "Auto (Fit VRAM)"
    assert ns1["resolve_fixed_context"]() == "auto"
    assert ns1["KV_CACHE_TYPE"] == "q8_0"
    assert ns1["PRELOAD_MODEL_TO_VRAM"] is False
    assert ns1["PARAMETER_MODE"] == "Model Default (Native)"
    assert ns1["THINKING_MODE"] == "Auto (Model Default)"
    assert ns1["resolve_thinking_mode"]() == "Auto (Model Default)"
    assert "PARAMETER_PRESETS" not in ns1
    assert set(ns1["RUNTIME_PARAM_KEYS"]) == {"num_ctx", "num_gpu", "num_batch", "num_thread", "num_predict"}
    assert set(ns1["SAMPLING_PARAM_KEYS"]) == {
        "temperature", "top_p", "top_k", "min_p",
        "repeat_penalty", "repeat_last_n", "presence_penalty", "frequency_penalty"
    }
    assert ns1["MANAGED_PARAM_KEYS"] == ns1["RUNTIME_PARAM_KEYS"] + ns1["SAMPLING_PARAM_KEYS"]
    assert ns1["detect_physical_cpu_cores"]() >= 1
    assert ns1["parse_int"]("64.0", "REPEAT_LAST_N") == 64
    assert ns1["parse_int"]("16,384", "DEFAULT_CONTEXT_LENGTH") == 16384

    ns1["FLASH_ATTENTION"] = False
    ns1["KV_CACHE_TYPE"] = "q8_0"
    env_guarded = ns1["build_ollama_env"]({"models": Path("/tmp/m")}, "auto")
    assert env_guarded["OLLAMA_FLASH_ATTENTION"] == "1"
    assert "OLLAMA_CONTEXT_LENGTH" not in env_guarded
    env_fixed = ns1["build_ollama_env"]({"models": Path("/tmp/m")}, 32768)
    assert env_fixed["OLLAMA_CONTEXT_LENGTH"] == "32768"
    ns1["FLASH_ATTENTION"] = True

    # PARAMETER_MODE = "Model Default (Native)" returns ONLY runtime keys (no sampling keys)
    bp_native, mode_native = ns1["get_base_params"]()
    assert mode_native == "Model Default (Native)" and bp_native["num_thread"] >= 1
    assert set(bp_native.keys()) == {"num_gpu", "num_batch", "num_thread", "num_predict"}
    assert all(k not in bp_native for k in ns1["SAMPLING_PARAM_KEYS"])

    # PARAMETER_MODE = "Custom (Manual)" returns runtime + all 8 sampling keys including presence & frequency penalty
    ns1["PARAMETER_MODE"] = "Custom (Manual)"
    ns1["TEMPERATURE"] = 0.65
    ns1["REPEAT_LAST_N"] = "128"
    ns1["PRESENCE_PENALTY"] = 0.35
    ns1["FREQUENCY_PENALTY"] = 0.2
    bp_custom, mode_custom = ns1["get_base_params"]()
    assert mode_custom == "Custom (Manual)"
    assert bp_custom["temperature"] == 0.65 and bp_custom["repeat_last_n"] == 128
    assert bp_custom["presence_penalty"] == 0.35 and bp_custom["frequency_penalty"] == 0.2
    assert all(k in bp_custom for k in ns1["SAMPLING_PARAM_KEYS"])

    ns1["REPEAT_LAST_N"] = "-5"
    try:
        ns1["get_base_params"]()
        raise AssertionError("Expected RuntimeSetupError for REPEAT_LAST_N=-5")
    except ns1["RuntimeSetupError"]:
        pass
    ns1["REPEAT_LAST_N"] = "64"
    ns1["PRESENCE_PENALTY"] = 0.0
    ns1["FREQUENCY_PENALTY"] = 0.0
    ns1["TEMPERATURE"] = 0.7
    ns1["PARAMETER_MODE"] = "Model Default (Native)"

    ns1["MAX_OUTPUT_TOKENS"] = "0"
    try:
        ns1["get_base_params"]()
        raise AssertionError("Expected RuntimeSetupError for MAX_OUTPUT_TOKENS=0")
    except ns1["RuntimeSetupError"]:
        pass
    ns1["MAX_OUTPUT_TOKENS"] = "4096"
    assert ns1["get_base_params"]()[0]["num_predict"] == 4096
    ns1["MAX_OUTPUT_TOKENS"] = "-1"

    ns1["DEFAULT_CONTEXT_LENGTH"] = "Default"
    assert ns1["resolve_fixed_context"]() is None
    ns1["DEFAULT_CONTEXT_LENGTH"] = "32768"
    assert ns1["resolve_fixed_context"]() == 32768
    ns1["DEFAULT_CONTEXT_LENGTH"] = "Auto (Fit VRAM)"
    assert ns1["resolve_fixed_context"]() == "auto"

    buf1 = io.StringIO()
    with redirect_stdout(buf1):
        ns1["render_report"]("Test", "Subtitle", [("Section", [("Status", ("ONLINE", "ok"))])], ["Note 1"])
    assert "BAMBOYSAN LLM RUNTIME COLAB" in buf1.getvalue() and "<div" not in buf1.getvalue()

    mf_lines = [
        "FROM /blobs/sha256-abc",
        'SYSTEM """',
        "Old multiline",
        'system prompt"""',
        "PARAMETER temperature 0.2",
        'SYSTEM "single line old"'
    ]
    assert ns1["strip_system_directives"](mf_lines) == [
        "FROM /blobs/sha256-abc",
        "PARAMETER temperature 0.2"
    ]
    formatted = ns1["format_system_directive"]('Hello """world"""')
    assert 'SYSTEM """' in formatted and '\\"\\"\\"' in formatted

    show_mm = {
        "model_info": {
            "general.architecture": "demo_arch",
            "clip.vision.context_length": 2048,
            "demo_arch.context_length": 131072,
            "demo_arch.block_count": 48,
            "demo_arch.attention.head_count_kv": 8,
            "demo_arch.attention.key_length": 128,
        }
    }
    assert ns1["native_context_from_show"](show_mm) == 131072
    assert ns1["resolve_num_ctx"](131072, None) == 131072
    assert ns1["resolve_num_ctx"](32768, 65536) == 32768

    # estimate_kv_cache_bytes: standard uniform, per-layer head_count_kv list, full_attention_interval, sliding window
    kv_uni, pt_uni, meta_uni = ns1["estimate_kv_cache_bytes"](show_mm, 32768, "q8_0", 1)
    assert meta_uni["hybrid"] is False and meta_uni["full_attn_layers"] == 48 and kv_uni > 0 and pt_uni > 0

    show_hybrid_list = {
        "model_info": {
            "general.architecture": "hybridnet",
            "hybridnet.context_length": 262144,
            "hybridnet.block_count": 40,
            "hybridnet.embedding_length": 2048,
            "hybridnet.attention.head_count_kv": [0, 0, 0, 4] * 10,
            "hybridnet.attention.key_length": 128,
            "hybridnet.attention.value_length": 128,
        }
    }
    show_uniform_40 = {
        "model_info": {
            "general.architecture": "hybridnet",
            "hybridnet.context_length": 262144,
            "hybridnet.block_count": 40,
            "hybridnet.embedding_length": 2048,
            "hybridnet.attention.head_count_kv": 4,
            "hybridnet.attention.key_length": 128,
            "hybridnet.attention.value_length": 128,
        }
    }
    kv_hl, pt_hl, meta_hl = ns1["estimate_kv_cache_bytes"](show_hybrid_list, 131072, "q8_0", 1)
    kv_u40, pt_u40, _ = ns1["estimate_kv_cache_bytes"](show_uniform_40, 131072, "q8_0", 1)
    assert meta_hl["hybrid"] is True and meta_hl["full_attn_layers"] == 10 and meta_hl["linear_layers"] == 30
    assert abs(pt_hl - pt_u40 / 4.0) < 1e-3 and kv_hl < kv_u40 * 0.4

    show_hybrid_interval = {
        "model_info": {
            "general.architecture": "demo_linear",
            "demo_linear.context_length": 262144,
            "demo_linear.block_count": 40,
            "demo_linear.embedding_length": 2048,
            "demo_linear.full_attention_interval": 4,
            "demo_linear.attention.head_count_kv": 4,
            "demo_linear.attention.key_length": 128,
            "demo_linear.attention.value_length": 128,
        }
    }
    kv_hi, pt_hi, meta_hi = ns1["estimate_kv_cache_bytes"](show_hybrid_interval, 131072, "q8_0", 1)
    assert meta_hi["hybrid"] is True and meta_hi["full_attn_layers"] == 10 and meta_hi["linear_layers"] == 30
    assert abs(pt_hi - pt_hl) < 1e-3 and kv_hi == kv_hl

    show_sliding = {
        "model_info": {
            "general.architecture": "demo_sw",
            "demo_sw.context_length": 131072,
            "demo_sw.block_count": 48,
            "demo_sw.attention.head_count_kv": 8,
            "demo_sw.attention.key_length": 128,
            "demo_sw.attention.sliding_window": 1024,
            "demo_sw.attention.sliding_window_pattern": 6,
        }
    }
    kv_sl, _, meta_sl = ns1["estimate_kv_cache_bytes"](show_sliding, 65536, "q8_0", 1)
    kv_no_sl, _, _ = ns1["estimate_kv_cache_bytes"](show_mm, 65536, "q8_0", 1)
    assert meta_sl["hybrid"] is True and meta_sl["full_attn_layers"] == 8 and kv_sl < kv_no_sl * 0.25

    # resolve_num_ctx("auto"): GPU fit, tight floor, over-VRAM hybrid (32K vs 16K), CPU-only
    ctx_fit = ns1["resolve_num_ctx"](131072, "auto", model_size=5 * 1024**3, info=show_hybrid_interval, gpu_vram_bytes=22.5 * 1024**3, kv_type="q8_0", parallel=1)
    assert ctx_fit == 131072, ctx_fit
    ctx_mid = ns1["resolve_num_ctx"](131072, "auto", model_size=16 * 1024**3, info=show_mm, gpu_vram_bytes=22.5 * 1024**3, kv_type="q8_0", parallel=1)
    assert ctx_mid == 32768, ctx_mid
    ctx_mid16 = ns1["resolve_num_ctx"](131072, "auto", model_size=17 * 1024**3, info=show_mm, gpu_vram_bytes=22.5 * 1024**3, kv_type="q8_0", parallel=1)
    assert ctx_mid16 == 16384, ctx_mid16
    ctx_floor = ns1["resolve_num_ctx"](131072, "auto", model_size=19 * 1024**3, info=show_mm, gpu_vram_bytes=22.5 * 1024**3, kv_type="q8_0", parallel=1)
    assert ctx_floor == 8192, ctx_floor
    ctx_over_hybrid = ns1["resolve_num_ctx"](262144, "auto", model_size=int(28.56 * 1024**3), info=show_hybrid_interval, gpu_vram_bytes=int(22.5 * 1024**3), kv_type="q8_0", parallel=1)
    assert ctx_over_hybrid == 32768, ctx_over_hybrid
    show_heavy_70b = {
        "model_info": {
            "general.architecture": "demo_dense",
            "demo_dense.context_length": 131072,
            "demo_dense.block_count": 80,
            "demo_dense.attention.head_count_kv": 8,
            "demo_dense.attention.key_length": 128,
        }
    }
    ctx_over_heavy = ns1["resolve_num_ctx"](131072, "auto", model_size=40 * 1024**3, info=show_heavy_70b, gpu_vram_bytes=int(22.5 * 1024**3), kv_type="q8_0", parallel=1)
    assert ctx_over_heavy == 16384, ctx_over_heavy

    # Bug #4B: VRAM-proportional hybrid KV cap (15 GB T4 -> 16384 vs 22.5 GB L4 / 40 GB A100 -> 32768)
    show_36l_dense = {
        "model_info": {
            "general.architecture": "demo_dense",
            "demo_dense.context_length": 131072,
            "demo_dense.block_count": 36,
            "demo_dense.attention.head_count_kv": 8,
            "demo_dense.attention.key_length": 128,
            "demo_dense.attention.value_length": 128,
        }
    }
    ctx_t4 = ns1["resolve_num_ctx"](131072, "auto", model_size=50 * 1024**3, info=show_36l_dense, gpu_vram_bytes=15 * 1024**3, kv_type="q8_0", parallel=1)
    ctx_l4 = ns1["resolve_num_ctx"](131072, "auto", model_size=50 * 1024**3, info=show_36l_dense, gpu_vram_bytes=int(22.5 * 1024**3), kv_type="q8_0", parallel=1)
    ctx_a100 = ns1["resolve_num_ctx"](131072, "auto", model_size=50 * 1024**3, info=show_36l_dense, gpu_vram_bytes=40 * 1024**3, kv_type="q8_0", parallel=1)
    assert ctx_t4 == 16384 and ctx_l4 == 32768 and ctx_a100 == 32768, (ctx_t4, ctx_l4, ctx_a100)

    assert ns1["resolve_num_ctx"](131072, "auto", model_size=8 * 1024**3, info=show_mm, gpu_vram_bytes=0) == 16384
    assert ns1["resolve_num_ctx"](8192, "auto", model_size=8 * 1024**3, info=show_mm, gpu_vram_bytes=0) == 8192

    fit_ok = ns1["analyze_vram_fit"](8 * 1024**3, show_mm, 16384, 131072, 40 * 1024**3, "f16", 1)
    assert fit_ok["status"] == "FIT" and fit_ok["badge"] == ("GPU FIT", "ok") and fit_ok["hybrid_attention"] is False
    fit_hyb = ns1["analyze_vram_fit"](8 * 1024**3, show_hybrid_interval, 32768, 262144, 24 * 1024**3, "q8_0", 1)
    assert fit_hyb["status"] == "FIT" and fit_hyb["hybrid_attention"] is True
    fit_over = ns1["analyze_vram_fit"](28 * 1024**3, show_mm, 131072, 131072, 40 * 1024**3, "f16", 1)
    assert fit_over["status"] == "OVER_VRAM" and "q8_0" in fit_over["recommendation"]
    fit_heavy = ns1["analyze_vram_fit"](31 * 1024**3, show_mm, 16384, 131072, 22 * 1024**3, "f16", 1)
    assert fit_heavy["status"] == "OVER_VRAM" and fit_heavy["recommendation"] == ""

    for raw, expected in [
        ("model:tag", {"type": "ollama", "tag": "model:tag"}),
        ("ollama pull sample-model:8b", {"type": "ollama", "tag": "sample-model:8b"}),
        ("hf.co/org/Test-GGUF", {"type": "hf_repo", "repo_id": "org/Test-GGUF", "quant": None}),
        ("hf.co/org/Test-GGUF:Q8_0", {"type": "hf_repo", "repo_id": "org/Test-GGUF", "quant": "Q8_0"}),
        ("https://huggingface.co/org/Test-GGUF/tree/main/UD-Q4_K_XL", {"type": "hf_repo", "repo_id": "org/Test-GGUF", "quant": "UD-Q4_K_XL"}),
        ("https://huggingface.co/u/r/blob/main/m-Q6_K.gguf?download=true", {"type": "hf_file", "repo_id": "u/r", "revision": "main", "file": "m-Q6_K.gguf"}),
        ("https://huggingface.co/org/Test-7B/blob/main/model.safetensors", {"type": "hf_safetensors", "repo_id": "org/Test-7B", "revision": "main", "quant": None}),
        ("https://huggingface.co/org/Test-7B/tree/fp16", {"type": "hf_repo", "repo_id": "org/Test-7B", "quant": None, "revision": "fp16"}),
    ]:
        assert ns1["parse_model_input"](raw) == expected, f"parse_model_input failed for {raw}"

    st_repo_files = [
        "README.md", "config.json", "generation_config.json", "tokenizer.json",
        "tokenizer_config.json", "merges.txt", "model.safetensors.index.json",
        "model-00001-of-00002.safetensors", "model-00002-of-00002.safetensors",
        "consolidated.safetensors", "original/consolidated.00.pth", "onnx/model.onnx"
    ]
    selected_st = ns1["select_safetensors_files"](st_repo_files)
    assert "model-00001-of-00002.safetensors" in selected_st and "config.json" in selected_st and "merges.txt" in selected_st
    assert "consolidated.safetensors" not in selected_st and "README.md" not in selected_st
    assert "original/consolidated.00.pth" not in selected_st and "onnx/model.onnx" not in selected_st
    assert ns1["select_safetensors_files"](["config.json", "README.md"]) == []
    assert ns1["select_safetensors_files"](["adapter_config.json", "adapter_model.safetensors"]) == []
    assert ns1["normalize_ollama_quantize"]("Q4_K_M") == "q4_K_M"
    assert ns1["normalize_ollama_quantize"]("FP16") == "f16"
    assert ns1["normalize_ollama_quantize"]("IQ4_XS") is None
    with tempfile.TemporaryDirectory() as td:
        st_dir = Path(td) / "my_st_model"
        st_dir.mkdir()
        (st_dir / "config.json").write_text("{}", encoding="utf-8")
        (st_dir / "model.safetensors").write_bytes(b"")
        assert ns1["parse_model_input"](str(st_dir)) == {"type": "local_safetensors", "path": str(st_dir)}

    sharded_repo_files = [
        "Sample-MoE-P3-LoRA-r2-F16.gguf",
        "mmproj-BF16.gguf",
        "UD-IQ2_XS/Sample-MoE-UD-IQ2_XS-00001-of-00002.gguf",
        "UD-IQ2_XS/Sample-MoE-UD-IQ2_XS-00002-of-00002.gguf",
        "UD-Q4_K_M/Sample-MoE-UD-Q4_K_M-00001-of-00002.gguf",
        "UD-Q4_K_M/Sample-MoE-UD-Q4_K_M-00002-of-00002.gguf",
        "UD-Q4_K_XL/Sample-MoE-UD-Q4_K_XL-00001-of-00002.gguf",
        "UD-Q4_K_XL/Sample-MoE-UD-Q4_K_XL-00002-of-00002.gguf",
    ]
    picked_default = ns1["select_gguf_file"](sharded_repo_files)
    assert picked_default == "UD-Q4_K_M/Sample-MoE-UD-Q4_K_M-00001-of-00002.gguf", picked_default
    assert ns1["select_gguf_file"](sharded_repo_files, quant_hint="UD-IQ2_XS") == "UD-IQ2_XS/Sample-MoE-UD-IQ2_XS-00001-of-00002.gguf"
    assert ns1["select_gguf_file"](sharded_repo_files, quant_hint="F16") is None
    assert ns1["select_auxiliary_gguf"](sharded_repo_files, "mmproj") == "mmproj-BF16.gguf"
    assert ns1["select_auxiliary_gguf"](sharded_repo_files, "lora") == "Sample-MoE-P3-LoRA-r2-F16.gguf"
    shards_ok, shards_miss = ns1["find_gguf_shards"](
        sharded_repo_files, "UD-Q4_K_M/Sample-MoE-UD-Q4_K_M-00002-of-00002.gguf"
    )
    assert shards_ok == [
        "UD-Q4_K_M/Sample-MoE-UD-Q4_K_M-00001-of-00002.gguf",
        "UD-Q4_K_M/Sample-MoE-UD-Q4_K_M-00002-of-00002.gguf",
    ] and shards_miss == []
    _, shards_missing = ns1["find_gguf_shards"](
        ["UD-Q4_K_M/m-00001-of-00002.gguf"], "UD-Q4_K_M/m-00001-of-00002.gguf"
    )
    assert shards_missing == ["UD-Q4_K_M/m-00002-of-00002.gguf"]
    assert ns1["extract_quant"]("model-MXFP4_MOE.gguf") == "MXFP4_MOE"

    size_map = {
        "UD-IQ2_XS/Sample-MoE-UD-IQ2_XS-00001-of-00002.gguf": 12 * 1024**3,
        "UD-IQ2_XS/Sample-MoE-UD-IQ2_XS-00002-of-00002.gguf": 10 * 1024**3,
        "UD-Q4_K_M/Sample-MoE-UD-Q4_K_M-00001-of-00002.gguf": 22 * 1024**3,
        "UD-Q4_K_M/Sample-MoE-UD-Q4_K_M-00002-of-00002.gguf": 11 * 1024**3,
        "UD-Q4_K_XL/Sample-MoE-UD-Q4_K_XL-00001-of-00002.gguf": 23 * 1024**3,
        "UD-Q4_K_XL/Sample-MoE-UD-Q4_K_XL-00002-of-00002.gguf": 11 * 1024**3,
    }
    variants = ns1["list_hf_quantizations"](sharded_repo_files, size_map)
    assert [v["quant"] for v in variants] == ["UD-IQ2_XS", "UD-Q4_K_M", "UD-Q4_K_XL"], variants
    assert variants[0]["shard_count"] == 2 and variants[0]["size_bytes"] == 22 * 1024**3
    assert ns1["vram_fit_label_for_size"](22 * 1024**3, 40 * 1024**3) == "GPU FIT"
    assert ns1["vram_fit_label_for_size"](34 * 1024**3, 40 * 1024**3) == "TIGHT VRAM"
    assert ns1["vram_fit_label_for_size"](33 * 1024**3, 24 * 1024**3) == "HYBRID / CPU OFFLOAD"
    assert ns1["vram_fit_label_for_size"](10 * 1024**3, 0) == "CPU ONLY"

    # Skip-if-installed, source_tag_map, and fast parameter matching tests
    assert ns1["normalize_source_key"]('  "ollama pull sample:8b"  ') == "sample:8b"
    assert ns1["normalize_source_key"]("https://huggingface.co/u/r/tree/main/UD-Q4_K_XL/") == "https://huggingface.co/u/r/tree/main/UD-Q4_K_XL"
    installed_sample = ["sample-moe-ud:ud-q4_k_xl", "sample-model:latest", "hf.co/user/Repo:Q4_K_M"]
    assert ns1["match_installed_tag"]("sample-model", installed_sample) == "sample-model:latest"
    assert ns1["match_installed_tag"]("hf.co/user/repo:q4_k_m", installed_sample) == "hf.co/user/Repo:Q4_K_M"
    assert ns1["match_installed_tag"]("sample-moe-ud:ud-q4_k_xl", installed_sample) == "sample-moe-ud:ud-q4_k_xl"
    assert ns1["match_installed_tag"]("missing:latest", installed_sample) is None
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        fake_logs = td_path / "logs"
        fake_logs.mkdir()
        (fake_logs / "installed_models.json").write_text(json.dumps({
            "source_tag_map": {"https://huggingface.co/u/r/": "r:q4_k_m"},
            "session_downloaded": [{"source": "sample-model", "ollama_tag": "sample-model:latest"}]
        }), encoding="utf-8")
        old_sf1 = ns1["STATE_FILE"]
        ns1["STATE_FILE"] = td_path / "missing_state.json"
        try:
            loaded_map = ns1["load_source_tag_map"]({"logs": fake_logs})
            assert loaded_map["https://huggingface.co/u/r"] == "r:q4_k_m"
            assert loaded_map["sample-model"] == "sample-model:latest"
        finally:
            ns1["STATE_FILE"] = old_sf1
    reused_tag, reused_flag = ns1["acquire_model"](
        "https://huggingface.co/org/Sample-MoE-UD-GGUF/tree/main/UD-Q4_K_XL",
        "", None, {"models": Path("/tmp"), "base": Path("/tmp")},
        installed_names=installed_sample,
        source_map={"https://huggingface.co/org/Sample-MoE-UD-GGUF/tree/main/UD-Q4_K_XL": "sample-moe-ud:ud-q4_k_xl"}
    )
    assert reused_tag == "sample-moe-ud:ud-q4_k_xl" and reused_flag is True
    reused_tag2, reused_flag2 = ns1["acquire_model"](
        "sample-model", "", None, {"models": Path("/tmp"), "base": Path("/tmp")},
        installed_names=installed_sample, source_map={}
    )
    assert reused_tag2 == "sample-model:latest" and reused_flag2 is True

    show_tuned = {
        "parameters": (
            "num_ctx                        32768\n"
            "num_gpu                        -1\n"
            "num_batch                      2048\n"
            "num_thread                     4\n"
            "num_predict                    -1\n"
            "temperature                    0.15\n"
            "top_p                          0.85\n"
            "top_k                          30\n"
            "min_p                          0.05\n"
            "repeat_penalty                 1.05\n"
            "repeat_last_n                  64\n"
            'stop                           "<|im_end|>"\n'
        ),
        "system": "Be concise."
    }
    target_match = {
        "num_ctx": 32768, "num_gpu": -1, "num_batch": 2048, "num_thread": 4, "num_predict": -1,
        "temperature": 0.15, "top_p": 0.85, "top_k": 30, "min_p": 0.05, "repeat_penalty": 1.05, "repeat_last_n": 64
    }
    assert ns1["parameters_already_match"](show_tuned, target_match, "") is True
    assert ns1["parameters_already_match"](show_tuned, target_match, "Be concise.") is True
    assert ns1["parameters_already_match"](show_tuned, target_match, "Different prompt") is False
    assert ns1["parameters_already_match"](show_tuned, {**target_match, "num_ctx": 65536}, "") is False
    assert ns1["parameters_already_match"](show_tuned, {k: v for k, v in target_match.items() if k != "num_ctx"}, "", expect_num_ctx=False) is False
    runtime_only_target = {"num_ctx": 32768, "num_gpu": -1, "num_batch": 2048, "num_thread": 4, "num_predict": -1}
    assert ns1["parameters_already_match"](show_tuned, runtime_only_target, "", strip_sampling=True) is False
    assert ns1["parameters_already_match"]({"parameters": "num_ctx 32768\nnum_gpu -1\nnum_batch 2048\nnum_thread 4\nnum_predict -1\n"}, runtime_only_target, "", strip_sampling=True) is True

    # Verify strip_sampling rebuild strips sampling overrides while preserving TEMPLATE & ADAPTER
    with tempfile.TemporaryDirectory() as td:
        old_tc = ns1["TEMP_CACHE_DIR"]
        old_show = ns1["show_model"]
        old_run = ns1["subprocess"].run
        written_modelfiles = []
        ns1["TEMP_CACHE_DIR"] = Path(td)
        ns1["show_model"] = lambda tag: {
            "model_info": {"general.architecture": "llama", "llama.context_length": 32768},
            "parameters": "num_ctx 32768\nnum_gpu -1\nnum_batch 2048\nnum_thread 4\nnum_predict -1\ntemperature 0.15\nrepeat_penalty 1.05\n"
        }
        def fake_sub_run(cmd, capture_output=False, text=False):
            if cmd[:3] == ["ollama", "show", "--modelfile"]:
                return type("R", (), {
                    "returncode": 0,
                    "stdout": (
                        "# Modelfile generated by \"ollama show\"\n"
                        "FROM /blobs/sha256-base\n"
                        "TEMPLATE \"\"\"{{ .Prompt }}\"\"\"\n"
                        "ADAPTER /blobs/sha256-lora\n"
                        "PARAMETER stop \"<|end|>\"\n"
                        "PARAMETER temperature 0.15\n"
                        "PARAMETER repeat_penalty 1.05\n"
                        "PARAMETER num_ctx 32768\n"
                    ),
                    "stderr": ""
                })()
            if cmd[:2] == ["ollama", "create"]:
                mf_path = Path(cmd[cmd.index("-f") + 1])
                written_modelfiles.append(mf_path.read_text(encoding="utf-8"))
                return type("R", (), {"returncode": 0, "stdout": "success", "stderr": ""})()
            return type("R", (), {"returncode": 1, "stdout": "", "stderr": "unexpected"})()
        ns1["subprocess"].run = fake_sub_run
        try:
            with redirect_stdout(io.StringIO()):
                ftag, fctx, _, _ = ns1["apply_inference_parameters"](
                    "sample:latest", 32768,
                    {"num_gpu": -1, "num_batch": 2048, "num_thread": 4, "num_predict": -1},
                    strip_sampling=True
                )
        finally:
            ns1["TEMP_CACHE_DIR"] = old_tc
            ns1["show_model"] = old_show
            ns1["subprocess"].run = old_run
        assert ftag == "sample:latest" and fctx == 32768 and len(written_modelfiles) == 1
        mf_out = written_modelfiles[0]
        assert "TEMPLATE" in mf_out and "ADAPTER /blobs/sha256-lora" in mf_out and 'PARAMETER stop "<|end|>"' in mf_out
        assert "temperature" not in mf_out and "repeat_penalty" not in mf_out and "PARAMETER num_ctx 32768" in mf_out
    assert 'f"FROM {model_tag}\\n\\n{extra_block}"' in c1
    assert "_run_ollama_create_stream" in c1
    assert "source_tag_map" in c1
    assert "max_workers=16" in c1

    raw_spinner = (
        "gathering model components \x1b[?25l\u280b gathering model components "
        "\x1b[2K\x1b[1G\u2819 gathering model components\n"
    )
    assert ns1["_clean_ollama_stream_segments"](raw_spinner) == ["gathering model components"] * 3
    fake_sha_long = "ecafa2a7ff2f4ece5adc973a3c5180b5d2cc567108ebb02a52bbf39606e55a75"
    noisy_stream = [
        raw_spinner,
        f"copying file sha256:{fake_sha_long} 1% \u280b gathering model components\n",
        f"copying file sha256:{fake_sha_long} 20% \u2819 gathering model components\n",
        f"copying file sha256:{fake_sha_long} 37% \u2826 gathering model components\n",
        f"copying file sha256:{fake_sha_long} 37% \u2827 gathering model components\n",
        f"copying file sha256:{fake_sha_long} 41% \u2838 gathering model components\n",
        f"copying file sha256:{fake_sha_long} 100%\n",
        f"parsing GGUF \u280b gathering model components\n",
        f"copying file sha256:{fake_sha_long} 100%\n",
        f"using existing layer sha256:{fake_sha_long}\n",
        "writing manifest\n",
        "success\n",
    ]
    old_popen = ns1["subprocess"].Popen
    ns1["subprocess"].Popen = lambda *a, **kw: type("P", (), {"stdout": iter(noisy_stream), "wait": lambda self: 0})()
    stream_buf = io.StringIO()
    try:
        with redirect_stdout(stream_buf):
            rc_s, lines_s = ns1["_run_ollama_create_stream"](["ollama", "create", "demo"])
    finally:
        ns1["subprocess"].Popen = old_popen
    printed_s = [ln.strip() for ln in stream_buf.getvalue().splitlines() if ln.strip()]
    assert rc_s == 0
    assert printed_s == [
        "gathering model components",
        "copying file sha256:ecafa2a7ff2f 20%",
        "copying file sha256:ecafa2a7ff2f 41%",
        "copying file sha256:ecafa2a7ff2f 100%",
        "parsing GGUF",
        "using existing layer sha256:ecafa2a7ff2f",
        "writing manifest",
        "success",
    ], printed_s

    fake_sha = "a" * 64
    assert ns1["extract_hf_lfs_sha256"](type("P", (), {"lfs": {"sha256": fake_sha.upper()}})()) == fake_sha
    assert ns1["extract_hf_lfs_sha256"](type("P", (), {"lfs": type("L", (), {"sha256": fake_sha})()})()) == fake_sha
    assert ns1["extract_hf_lfs_sha256"](type("P", (), {"lfs": {"sha256": "not-a-sha"}})()) is None
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        gguf_src = td_path / "sample-Q4_K_M.gguf"
        gguf_src.write_bytes(b"GGUF-TEST-PAYLOAD-123456")
        real_sha = ns1["compute_file_sha256"](gguf_src)
        assert len(real_sha) == 64
        blobs_root = td_path / "ollama_models"
        old_om = ns1["os"].environ.get("OLLAMA_MODELS")
        old_urlopen = ns1["urllib"].request.urlopen
        ns1["os"].environ["OLLAMA_MODELS"] = str(blobs_root)
        try:
            class FakeResp:
                def __init__(self, status=200, lines=()):
                    self.status = status
                    self._lines = list(lines)
                def __enter__(self): return self
                def __exit__(self, *a): return False
                def __iter__(self): return iter(self._lines)

            def fake_fail_urlopen(req, timeout=15):
                if req.get_method() == "HEAD":
                    return FakeResp(200)
                return FakeResp(200, [b'{"error":"simulated create failure"}\n'])
            ns1["urllib"].request.urlopen = fake_fail_urlopen
            ok_fail, reason_fail = ns1["_register_gguf_zerocopy"](gguf_src, "sample:q4_k_m", delete_source=True, known_sha256=real_sha, expected_size=gguf_src.stat().st_size)
            assert ok_fail is False and "simulated" in reason_fail
            assert gguf_src.exists() and not (blobs_root / "blobs" / f"sha256-{real_sha}").exists()

            def fake_ok_urlopen(req, timeout=15):
                if req.get_method() == "HEAD":
                    return FakeResp(200)
                return FakeResp(200, [b'{"status":"using existing layer"}\n', b'{"status":"success"}\n'])
            ns1["urllib"].request.urlopen = fake_ok_urlopen
            ok_hl, _ = ns1["_register_gguf_zerocopy"](gguf_src, "sample:q4_k_m", delete_source=False)
            assert ok_hl is True and gguf_src.exists() and (blobs_root / "blobs" / f"sha256-{real_sha}").exists()

            (blobs_root / "blobs" / f"sha256-{real_sha}").unlink()
            ok_mv, _ = ns1["_register_gguf_zerocopy"](gguf_src, "sample:q4_k_m", delete_source=True, known_sha256=real_sha, expected_size=gguf_src.stat().st_size)
            assert ok_mv is True and (not gguf_src.exists()) and (blobs_root / "blobs" / f"sha256-{real_sha}").exists()
        finally:
            ns1["urllib"].request.urlopen = old_urlopen
            if old_om is None: ns1["os"].environ.pop("OLLAMA_MODELS", None)
            else: ns1["os"].environ["OLLAMA_MODELS"] = old_om
    # Bug #3: Legacy parameter_preset upgrade migration populates sampling_overridden_models
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        fake_logs = td_path / "logs"
        fake_logs.mkdir()
        (fake_logs / "installed_models.json").write_text(json.dumps({
            "parameter_preset": "Coding Agent",
            "installed_models": ["legacy-a:latest"],
            "active_model": "legacy-b:q4_k_m",
            "system_prompt_configured": True
        }), encoding="utf-8")
        old_sf1 = ns1["STATE_FILE"]
        ns1["STATE_FILE"] = td_path / "missing_state.json"
        try:
            migrated_sampling = ns1["load_sampling_overridden_models"]({"logs": fake_logs})
            assert "legacy-a:latest" in migrated_sampling and "legacy-b:q4_k_m" in migrated_sampling, migrated_sampling
            migrated_sys = ns1["load_system_prompt_overridden_models"]({"logs": fake_logs})
            assert "legacy-a:latest" in migrated_sys and "legacy-b:q4_k_m" in migrated_sys, migrated_sys
        finally:
            ns1["STATE_FILE"] = old_sf1

    # Bug #4A: Clearing previously injected SYSTEM_PROMPT back to "" triggers strip_system_directives
    show_with_sys = {
        "parameters": "num_ctx 32768\nnum_gpu -1\nnum_batch 2048\nnum_thread 4\nnum_predict -1\n",
        "system": "Old injected prompt."
    }
    runtime_only_sys = {"num_ctx": 32768, "num_gpu": -1, "num_batch": 2048, "num_thread": 4, "num_predict": -1}
    assert ns1["parameters_already_match"](show_with_sys, runtime_only_sys, "", strip_system=True) is False
    assert ns1["parameters_already_match"]({**show_with_sys, "system": ""}, runtime_only_sys, "", strip_system=True) is True
    with tempfile.TemporaryDirectory() as td:
        old_tc = ns1["TEMP_CACHE_DIR"]
        old_show = ns1["show_model"]
        old_run = ns1["subprocess"].run
        old_sp = ns1["SYSTEM_PROMPT"]
        written_mfs = []
        ns1["TEMP_CACHE_DIR"] = Path(td)
        ns1["SYSTEM_PROMPT"] = ""
        ns1["show_model"] = lambda tag: {
            "model_info": {"general.architecture": "llama", "llama.context_length": 32768},
            "parameters": "num_ctx 32768\nnum_gpu -1\nnum_batch 2048\nnum_thread 4\nnum_predict -1\n",
            "system": "Old injected prompt."
        }
        def fake_strip_sys_run(cmd, capture_output=False, text=False):
            if cmd[:3] == ["ollama", "show", "--modelfile"]:
                return type("R", (), {
                    "returncode": 0,
                    "stdout": (
                        "FROM /blobs/sha256-base\n"
                        'TEMPLATE """{{ .Prompt }}"""\n'
                        "ADAPTER /blobs/sha256-lora\n"
                        'SYSTEM """\nOld injected prompt.\n"""\n'
                        "PARAMETER num_ctx 32768\n"
                    ),
                    "stderr": ""
                })()
            if cmd[:2] == ["ollama", "create"]:
                written_mfs.append(Path(cmd[cmd.index("-f") + 1]).read_text(encoding="utf-8"))
                return type("R", (), {"returncode": 0, "stdout": "success", "stderr": ""})()
            return type("R", (), {"returncode": 1, "stdout": "", "stderr": "err"})()
        ns1["subprocess"].run = fake_strip_sys_run
        try:
            with redirect_stdout(io.StringIO()):
                ns1["apply_inference_parameters"](
                    "sample:latest", 32768,
                    {"num_gpu": -1, "num_batch": 2048, "num_thread": 4, "num_predict": -1},
                    strip_system=True
                )
        finally:
            ns1["TEMP_CACHE_DIR"] = old_tc
            ns1["show_model"] = old_show
            ns1["subprocess"].run = old_run
            ns1["SYSTEM_PROMPT"] = old_sp
        assert len(written_mfs) == 1
        assert "SYSTEM" not in written_mfs[0] and "TEMPLATE" in written_mfs[0] and "ADAPTER /blobs/sha256-lora" in written_mfs[0]

    print("[PASS] Cell 1 unit tests passed")

    # 7. Cell 2 & GATEWAY_CODE unit tests
    assert ns2["normalize_custom_url"]("api.domain.com/") == "https://api.domain.com"
    assert ns2["normalize_ngrok_domain"]("https://my-app.ngrok-free.app/v1") == "my-app.ngrok-free.app"
    assert ns2["normalize_ngrok_domain"]("my-app.ngrok-free.app/") == "my-app.ngrok-free.app"
    fake_cf_log = (
        'ERR Post "https://api.trycloudflare.com/tunnel": retrying\n'
        'INF https://www.trycloudflare.com\n'
        'INF |  https://alpha-beta-gamma.trycloudflare.com  |\n'
    )
    assert ns2["extract_trycloudflare_url"](fake_cf_log) == "https://alpha-beta-gamma.trycloudflare.com"
    assert ns2["extract_trycloudflare_url"]('Post "https://api.trycloudflare.com/tunnel"') is None
    assert ns2["extract_localhost_run_url"]('{"event":"tcpip-forward","address":"abc12345.lhr.life"}\n') == "https://abc12345.lhr.life"
    assert ns2["extract_localhost_run_url"]('admin https://admin.localhost.run\ntunneled: https://xyz987.lhr.rocks\n') == "https://xyz987.lhr.rocks"
    assert ns2["extract_localhost_run_url"]('{"address":"admin.localhost.run"}\n{"address":"127.0.0.1"}\n{"address":"0.0.0.0"}\n{"address":"80"}\n{"status":"fail","address":"bad.lhr.life"}\n') is None
    assert "port_listening(OPENWEBUI_PORT)" in c2 and "port_listening(GATEWAY_PORT)" in c2
    with tempfile.TemporaryDirectory() as td:
        bad_state = Path(td) / "corrupt_state.json"
        bad_state.write_text("{corrupt", encoding="utf-8")
        old_sf = ns2["STATE_FILE"]
        ns2["STATE_FILE"] = bad_state
        try:
            assert "drive_workspace" in ns2["load_workspace_state"]()
        finally:
            ns2["STATE_FILE"] = old_sf
    assert "nokey@localhost.run" in c2 and "cleanup_failed_launch" in c2
    assert "X-Forwarded-Proto" in ns2["GATEWAY_CODE"]
    assert 404 not in ns2["VALID_HEALTH_CODES"] and 403 not in ns2["VALID_HEALTH_CODES"]
    assert 200 in ns2["VALID_HEALTH_CODES"] and 401 in ns2["VALID_HEALTH_CODES"]
    assert ns2["proc_alive"](type("P", (), {"poll": lambda self: None})(), 999999) is True
    assert ns2["proc_alive"](type("P", (), {"poll": lambda self: 1})(), 999999) is False
    assert "--protocol" in c2 and "http2" in c2
    assert "stop_evt.is_set()" in c2
    assert 'active_service.json").unlink(missing_ok=True)' in c2
    assert '"accept-encoding"' in ns2["GATEWAY_CODE"] and '"origin"' in ns2["GATEWAY_CODE"]
    assert "CF-Connecting-IP" in ns2["GATEWAY_CODE"] and "X-Accel-Buffering" in ns2["GATEWAY_CODE"]
    assert "asyncio.to_thread(save_metrics)" in ns2["GATEWAY_CODE"]
    assert "except ConnectionError:" in ns2["GATEWAY_CODE"]
    assert "keepalive_timeout=60" in ns2["GATEWAY_CODE"]
    assert "ensure_pip_packages" in c1 and "ensure_pip_packages" in c2
    with tempfile.TemporaryDirectory() as td:
        target_json = Path(td) / "sub" / "state.json"
        ns2["write_json_atomic"](target_json, {"ok": True})
        assert json.loads(target_json.read_text(encoding="utf-8")) == {"ok": True}
    buf2 = io.StringIO()
    with redirect_stdout(buf2):
        ns2["render_report"]("URL Tunnel", "Online", [("Public Endpoints", [("TryCloudflare", {"text": "https://a.trycloudflare.com", "badge": ("VERIFIED", "ok")})])])
    assert "https://a.trycloudflare.com" in buf2.getvalue() and "<div" not in buf2.getvalue()
    snippets = ns2["build_client_snippets"]("https://api.domain.com", "sk-test1234567890abcd", "my-model:latest", mask_key=False)
    assert len(snippets) == 3 and "OpenAI(" in snippets[1][1] and "sk-test1234567890abcd" in snippets[0][1]

    # Workstream 2: MASK_API_KEY_IN_OUTPUT = True/False tests
    assert ns2["MASK_API_KEY_IN_OUTPUT"] is False
    assert ns2["mask_api_key_display"]("sk-2dfb1234567890aeb") == "sk-2dfb...0aeb"
    assert ns2["format_api_key_for_output"]("sk-2dfb1234567890aeb", mask_output=True) == "sk-2dfb...0aeb"
    assert ns2["format_api_key_for_output"]("sk-2dfb1234567890aeb", mask_output=False) == "sk-2dfb1234567890aeb"
    masked_snippets = ns2["build_client_snippets"]("https://api.domain.com", "sk-2dfb1234567890aeb", "my-model:latest", mask_key=True)
    for _, body in masked_snippets:
        assert "sk-2dfb1234567890aeb" not in body and "sk-2dfb...0aeb" in body

    # All 3 SELECT_SERVICE modes + legacy URL Tunnel + Dual Mode tunnel planning
    svc_cases = [
        ("URL Tunnel (API Only)", ("URL_TUNNEL", True, None, False)),
        ("URL Tunnel", ("URL_TUNNEL", True, None, False)),
        ("Open WebUI (Chat + Thinking UI)", ("OPENWEBUI", False, "openwebui", False)),
        ("Dual Mode (API Tunnel + Open WebUI)", ("DUAL_OPENWEBUI", True, "openwebui", True)),
    ]
    for label, exp in svc_cases:
        plan = ns2["parse_service_selection"](label)
        assert (plan["code"], plan["expose_api"], plan["webui"], plan["dual"]) == exp, (label, plan)
    assert ns2["resolve_dual_tunnel_methods"]("TryCloudflare (Free, No Token)") == ("TryCloudflare (Free, No Token)", "TryCloudflare (Free, No Token)")
    assert ns2["resolve_dual_tunnel_methods"]("Cloudflare Named Tunnel (Custom Domain)") == ("Cloudflare Named Tunnel (Custom Domain)", "TryCloudflare (Free, No Token)")
    assert ns2["resolve_dual_tunnel_methods"]("Ngrok (Auth Token Required)") == ("Ngrok (Auth Token Required)", "TryCloudflare (Free, No Token)")

    # Open WebUI routes through :11435, disables persistent config, enables initial admin signup, and isolates venv
    ow_env_locked = ns2["build_openwebui_env"]("/content/ow", "sec-123", gateway_api_key="sk-internal-999", allow_signup=False)
    assert ow_env_locked["OPENAI_API_BASE_URL"] == "http://127.0.0.1:11435/v1"
    assert ow_env_locked["OPENAI_API_KEY"] == "sk-internal-999"
    assert ow_env_locked["ENABLE_PERSISTENT_CONFIG"] == "false"
    assert ow_env_locked["ENABLE_INITIAL_ADMIN_SIGNUP"] == "true"
    assert ow_env_locked["ENABLE_SIGNUP"] == "false"
    assert ow_env_locked["ENABLE_OLLAMA_API"] == "false" and ow_env_locked["OLLAMA_BASE_URL"] == ""
    assert "11434" not in json.dumps(ow_env_locked)

    ow_env_open = ns2["build_openwebui_env"]("/content/ow", "sec-123", gateway_api_key="sk-internal-999", allow_signup=True)
    assert ow_env_open["ENABLE_PERSISTENT_CONFIG"] == "false"
    assert ow_env_open["ENABLE_INITIAL_ADMIN_SIGNUP"] == "true"
    assert ow_env_open["ENABLE_SIGNUP"] == "true"

    assert ns2["OPENWEBUI_PORT"] == 3000 and ns2["OPENWEBUI_PORT"] != 8080
    assert ns2["OPENWEBUI_VENV_DIR"] == Path("/content/openwebui_venv")
    assert ns2["OPENWEBUI_PYTHON_VERSION"] == "3.12"
    assert ns2["LOCAL_UV_CACHE_DIR"].as_posix().startswith("/content/") and "/drive/" not in ns2["LOCAL_UV_CACHE_DIR"].as_posix()
    assert ns2["LOCAL_UV_PYTHON_DIR"].as_posix().startswith("/content/") and "/drive/" not in ns2["LOCAL_UV_PYTHON_DIR"].as_posix()
    assert ns2["LOCAL_PIP_CACHE_DIR"].as_posix().startswith("/content/") and "/drive/" not in ns2["LOCAL_PIP_CACHE_DIR"].as_posix()

    # wait_for_local_port() must REJECT HTTP 404, mismatched expected_text, and dead proc; ACCEPT 200 + expected_text + live proc
    old_u2 = ns2["urllib"].request.urlopen
    old_sleep2 = ns2["time"].sleep
    ns2["time"].sleep = lambda _s: None
    live_proc = type("LiveP", (), {"poll": lambda self: None})()
    dead_proc = type("DeadP", (), {"poll": lambda self: 1})()

    class _FakeResp:
        def __init__(self, status, body):
            self.status = status
            self._body = body
        def read(self, n=-1):
            return self._body
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False

    try:
        # 1) HTTP 404 from alien service (e.g. Colab backend) MUST be rejected
        def _urlopen_404(url, timeout=3):
            raise ns2["urllib"].error.HTTPError(url, 404, "Not Found", {}, io.BytesIO(b"not found"))
        ns2["urllib"].request.urlopen = _urlopen_404
        assert ns2["wait_for_local_port"](3000, timeout=0.05, path="/health", proc=live_proc, ok_codes=(200,), expected_text="true") is False

        # 2) HTTP 200 without expected_text MUST be rejected
        ns2["urllib"].request.urlopen = lambda url, timeout=3: _FakeResp(200, b'{"status": false}')
        assert ns2["wait_for_local_port"](3000, timeout=0.05, path="/health", proc=live_proc, ok_codes=(200,), expected_text="true") is False

        # 3) HTTP 200 with expected_text but dead proc MUST be rejected
        ns2["urllib"].request.urlopen = lambda url, timeout=3: _FakeResp(200, b'{"status": true}')
        assert ns2["wait_for_local_port"](3000, timeout=0.05, path="/health", proc=dead_proc, ok_codes=(200,), expected_text="true") is False

        # 4) HTTP 200 with expected_text AND live proc MUST succeed
        assert ns2["wait_for_local_port"](3000, timeout=1, path="/health", proc=live_proc, ok_codes=(200,), expected_text="true") is True
    finally:
        ns2["urllib"].request.urlopen = old_u2
        ns2["time"].sleep = old_sleep2

    assert "if port_listening(OPENWEBUI_PORT):" in c2

    # build_uv_env strips UV_SYSTEM_PYTHON / PIP_REQUIRE_VIRTUALENV and keeps caches strictly on local NVMe
    uv_env = ns2["build_uv_env"]({"PATH": "/usr/bin", "UV_SYSTEM_PYTHON": "1", "PIP_REQUIRE_VIRTUALENV": "1"})
    assert "UV_SYSTEM_PYTHON" not in uv_env and "PIP_REQUIRE_VIRTUALENV" not in uv_env
    assert uv_env["UV_LINK_MODE"] == "copy"
    assert uv_env["UV_CACHE_DIR"] == str(ns2["LOCAL_UV_CACHE_DIR"]) and "/drive/" not in Path(uv_env["UV_CACHE_DIR"]).as_posix()
    assert uv_env["UV_PYTHON_INSTALL_DIR"] == str(ns2["LOCAL_UV_PYTHON_DIR"])

    with tempfile.TemporaryDirectory() as td:
        fake_venv = Path(td) / "openwebui_venv"
        cmd_fallback = ns2["resolve_openwebui_command"](fake_venv)
        assert cmd_fallback[0] == str(fake_venv / "bin" / "python") and cmd_fallback[1:3] == ["-m", "open_webui"]
        fake_bin = fake_venv / "bin" / "open-webui"
        fake_bin.parent.mkdir(parents=True, exist_ok=True)
        fake_bin.write_text("#!/bin/sh\n", encoding="utf-8")
        cmd_bin = ns2["resolve_openwebui_command"](fake_venv)
        assert cmd_bin[0] == str(fake_bin) and "serve" in cmd_bin
    assert "OPENWEBUI_VENV_DIR" in c2 and '"--seed"' in c2 and '"virtualenv"' in c2
    assert '"-m", "venv"' not in c2, "Cell 2 must not call python -m venv (broken ensurepip on Google Colab)"
    assert "GATEWAY_INTERNAL_KEY" in c2 and "sk-internal-" in c2

    # Regression tests for ensure_openwebui():
    # 1) Happy path via uv (--python 3.12 --seed + local NVMe cache, never Drive FUSE)
    # 2) Seeded fallback when uv pip fails (reuses seeded 3.12 venv_pip + local NVMe pip cache, no python -m venv)
    # 3) virtualenv fallback when uv is unavailable (avoids broken ensurepip)
    # 4) Post-install verification guard raises RuntimeSetupError pointing to openwebui_install.log
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        fake_venv = td_path / "openwebui_venv"
        fake_logs = td_path / "runtime_logs"
        fake_base = td_path / "drive" / "MyDrive" / "AI_LLM_Workspace"
        fake_uv_cache = td_path / "local_uv_cache"
        fake_uv_py = td_path / "local_uv_python"
        fake_pip_cache = td_path / "local_pip_cache"

        old_venv = ns2["OPENWEBUI_VENV_DIR"]
        old_logs = ns2["LOCAL_LOG_DIR"]
        old_uv_cache = ns2["LOCAL_UV_CACHE_DIR"]
        old_uv_py = ns2["LOCAL_UV_PYTHON_DIR"]
        old_pip_cache = ns2["LOCAL_PIP_CACHE_DIR"]
        old_cache_drive = ns2["CACHE_BUILD_IN_DRIVE"]
        old_which = ns2["shutil"].which
        old_run_logged = ns2["run_logged"]
        old_sub_run = ns2["subprocess"].run

        try:
            ns2["OPENWEBUI_VENV_DIR"] = fake_venv
            ns2["LOCAL_LOG_DIR"] = fake_logs
            ns2["LOCAL_UV_CACHE_DIR"] = fake_uv_cache
            ns2["LOCAL_UV_PYTHON_DIR"] = fake_uv_py
            ns2["LOCAL_PIP_CACHE_DIR"] = fake_pip_cache
            ns2["CACHE_BUILD_IN_DRIVE"] = False

            # Scenario 1 & 2: uv venv --python 3.12 --seed succeeds, uv pip install uses local NVMe cache then fails -> seeded pip fallback
            calls = []
            def _fake_seeded_fallback(cmd, log_path, cwd=None, env=None, label="Command"):
                calls.append((label, list(cmd), dict(env or {})))
                if label == "uv venv openwebui":
                    assert "--python" in cmd and "3.12" in cmd and "--seed" in cmd, cmd
                    assert env is not None and "UV_SYSTEM_PYTHON" not in env and env.get("UV_LINK_MODE") == "copy"
                    (fake_venv / "bin").mkdir(parents=True, exist_ok=True)
                    (fake_venv / "bin" / "python").write_text("#!/bin/sh\n", encoding="utf-8")
                    (fake_venv / "bin" / "pip").write_text("#!/bin/sh\n", encoding="utf-8")
                elif label == "uv pip install open-webui":
                    cache_idx = cmd.index("--cache-dir")
                    cache_arg = cmd[cache_idx + 1]
                    assert cache_arg == str(fake_uv_cache) and "MyDrive" not in cache_arg, cache_arg
                    raise RuntimeError("simulated uv pip failure")
                elif label == "venv pip install open-webui":
                    cache_idx = cmd.index("--cache-dir")
                    cache_arg = cmd[cache_idx + 1]
                    assert cache_arg == str(fake_pip_cache) and "MyDrive" not in cache_arg, cache_arg
                    assert cmd[0] == str(fake_venv / "bin" / "pip") and "open-webui" in cmd
                    (fake_venv / "bin" / "open-webui").write_text("#!/bin/sh\n", encoding="utf-8")

            ns2["shutil"].which = lambda name: "/usr/bin/uv" if name == "uv" else old_which(name)
            ns2["run_logged"] = _fake_seeded_fallback
            ns2["subprocess"].run = lambda *a, **kw: type("R", (), {"returncode": 1, "stdout": ""})()
            with redirect_stdout(io.StringIO()):
                ns2["ensure_openwebui"](fake_base)
            assert [lbl for lbl, _, _ in calls] == [
                "uv venv openwebui",
                "uv pip install open-webui",
                "venv pip install open-webui",
            ], calls
            assert (fake_venv / "bin" / "open-webui").exists()

            # Scenario 3: uv unavailable -> virtualenv fallback (never python -m venv) + local NVMe pip cache
            shutil.rmtree(fake_venv, ignore_errors=True)
            calls_ve = []
            def _fake_virtualenv_fallback(cmd, log_path, cwd=None, env=None, label="Command"):
                calls_ve.append((label, list(cmd)))
                assert not ("-m" in cmd and "venv" in cmd), f"Must never invoke python -m venv: {cmd}"
                if label == "virtualenv openwebui":
                    assert "-m" in cmd and "virtualenv" in cmd, cmd
                    (fake_venv / "bin").mkdir(parents=True, exist_ok=True)
                    (fake_venv / "bin" / "python").write_text("#!/bin/sh\n", encoding="utf-8")
                    (fake_venv / "bin" / "pip").write_text("#!/bin/sh\n", encoding="utf-8")
                elif label == "venv pip install open-webui":
                    cache_idx = cmd.index("--cache-dir")
                    assert cmd[cache_idx + 1] == str(fake_pip_cache)
                    (fake_venv / "bin" / "open-webui").write_text("#!/bin/sh\n", encoding="utf-8")

            ns2["shutil"].which = lambda name: None if name == "uv" else old_which(name)
            ns2["run_logged"] = _fake_virtualenv_fallback
            with redirect_stdout(io.StringIO()):
                ns2["ensure_openwebui"](fake_base)
            assert [lbl for lbl, _ in calls_ve] == [
                "pip install virtualenv",
                "virtualenv openwebui",
                "venv pip install open-webui",
            ], calls_ve
            assert (fake_venv / "bin" / "open-webui").exists()

            # Scenario 4: Post-install guard raises RuntimeSetupError pointing to openwebui_install.log
            (fake_venv / "bin" / "open-webui").unlink()
            ns2["shutil"].which = lambda name: "/usr/bin/uv" if name == "uv" else old_which(name)
            ns2["run_logged"] = lambda cmd, log_path, cwd=None, env=None, label="Command": None
            ns2["subprocess"].run = lambda *a, **kw: type("R", (), {"returncode": 1, "stdout": ""})()
            failed_verify = False
            try:
                with redirect_stdout(io.StringIO()):
                    ns2["ensure_openwebui"](fake_base)
            except ns2["RuntimeSetupError"] as err:
                failed_verify = "openwebui_install.log" in " ".join(err.actions)
            assert failed_verify, "ensure_openwebui must raise RuntimeSetupError pointing to install_log when verification fails"
            # Scenario 5: Skip redundant Drive wheel-cache re-upload when restored cache is unchanged
            shutil.rmtree(fake_venv, ignore_errors=True)
            shutil.rmtree(fake_uv_cache, ignore_errors=True)
            fake_uv_cache.mkdir(parents=True, exist_ok=True)
            drive_arch = fake_base / "service_cache" / "openwebui_uv_cache.tar.zst"
            drive_arch.parent.mkdir(parents=True, exist_ok=True)
            drive_arch.write_bytes(b"fake-zst")
            tar_cmds = []
            old_verify_zst = ns2["verify_zst_archive"]
            ns2["verify_zst_archive"] = lambda p: Path(p).exists()
            ns2["CACHE_BUILD_IN_DRIVE"] = True
            def _fake_tar_sub_run(cmd, *a, **kw):
                if isinstance(cmd, (list, tuple)) and cmd and cmd[0] == "tar":
                    tar_cmds.append(list(cmd))
                    if "-xf" in cmd:
                        (fake_uv_cache / "wheel1.whl").write_bytes(b"12345")
                    return type("R", (), {"returncode": 0, "stdout": ""})()
                return type("R", (), {"returncode": 1, "stdout": ""})()
            def _fake_uv_ok(cmd, log_path, cwd=None, env=None, label="Command"):
                if label == "uv venv openwebui":
                    (fake_venv / "bin").mkdir(parents=True, exist_ok=True)
                    (fake_venv / "bin" / "python").write_text("#!/bin/sh\n", encoding="utf-8")
                    (fake_venv / "bin" / "pip").write_text("#!/bin/sh\n", encoding="utf-8")
                elif label == "uv pip install open-webui":
                    (fake_venv / "bin" / "open-webui").write_text("#!/bin/sh\n", encoding="utf-8")
            try:
                ns2["shutil"].which = lambda name: "/usr/bin/uv" if name == "uv" else old_which(name)
                ns2["run_logged"] = _fake_uv_ok
                ns2["subprocess"].run = _fake_tar_sub_run
                with redirect_stdout(io.StringIO()):
                    ns2["ensure_openwebui"](fake_base)
                assert any("-xf" in c for c in tar_cmds), f"Expected cache restore tar -xf: {tar_cmds}"
                assert not any("-cf" in c for c in tar_cmds), f"Unchanged restored cache must skip tar -cf re-upload: {tar_cmds}"
            finally:
                ns2["verify_zst_archive"] = old_verify_zst
                ns2["CACHE_BUILD_IN_DRIVE"] = False
        finally:
            ns2["OPENWEBUI_VENV_DIR"] = old_venv
            ns2["LOCAL_LOG_DIR"] = old_logs
            ns2["LOCAL_UV_CACHE_DIR"] = old_uv_cache
            ns2["LOCAL_UV_PYTHON_DIR"] = old_uv_py
            ns2["LOCAL_PIP_CACHE_DIR"] = old_pip_cache
            ns2["CACHE_BUILD_IN_DRIVE"] = old_cache_drive
            ns2["shutil"].which = old_which
            ns2["run_logged"] = old_run_logged
            ns2["subprocess"].run = old_sub_run

    gw_tree = ast.parse(ns2["GATEWAY_CODE"])
    pure_funcs = {
        "mask_key", "_normalize_metric_entry", "load_existing_metrics", "record_metric",
        "check_rate_limit", "extract_key", "match_api_key", "extract_tokens_from_tail",
        "resolve_default_think", "build_thinking_candidates", "apply_thinking_default"
    }
    gw_ns = {
        "hashlib": hashlib,
        "hmac": hmac,
        "json": json,
        "time": time,
        "datetime": datetime.datetime,
        "deque": collections.deque,
        "Path": Path,
        "USAGE_FILE": Path("/tmp/nonexistent_usage.json"),
        "API_KEYS": ["sk-external-1234567890abcdef"],
        "INTERNAL_KEY": "sk-internal-secret-999",
        "INTERNAL_KEY_ID": "webui-internal",
        "RATE_LIMIT_RPM": 2,
        "RATE_WINDOWS": {},
        "METRICS": {},
        "METRICS_DIRTY": False,
    }
    for node in gw_tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in pure_funcs:
            exec(compile(ast.Module(body=[node], type_ignores=[]), "<gw>", "exec"), gw_ns)

    masked = gw_ns["mask_key"]("sk-1234567890abcdef")
    assert masked.startswith("sk-123...cdef#") and "1234567890" not in masked

    # Fix #2: GATEWAY_INTERNAL_KEY auth, rate-limit exemption, quota isolation, and webui-internal metrics
    mk_req = lambda hdrs: type("Req", (), {"headers": hdrs})()
    assert gw_ns["match_api_key"](mk_req({"Authorization": "Bearer sk-internal-secret-999"})) == (True, "webui-internal")
    ext_ok, ext_id = gw_ns["match_api_key"](mk_req({"Authorization": "Bearer sk-external-1234567890abcdef"}))
    assert ext_ok is True and ext_id != "webui-internal"
    assert gw_ns["match_api_key"](mk_req({"Authorization": "Bearer sk-wrong"})) == (False, "invalid")
    # Also authenticates as webui-internal even when external API_KEYS is empty (open mode)
    old_ak = gw_ns["API_KEYS"]
    gw_ns["API_KEYS"] = []
    assert gw_ns["match_api_key"](mk_req({"Authorization": "Bearer sk-internal-secret-999"})) == (True, "webui-internal")
    assert gw_ns["match_api_key"](mk_req({})) == (True, "open")
    gw_ns["API_KEYS"] = old_ak

    # Internal key never gets rate-limited and never consumes external key quota
    for _ in range(10):
        assert gw_ns["check_rate_limit"]("webui-internal") == (True, None, 0)
    assert gw_ns["check_rate_limit"]("k1")[0] is True
    assert gw_ns["check_rate_limit"]("k1")[0] is True
    assert gw_ns["check_rate_limit"]("k1")[0] is False
    assert gw_ns["check_rate_limit"]("webui-internal") == (True, None, 0)
    gw_ns["record_metric"]("webui-internal", 200, 0.8, "demo:latest", 50, 120)
    assert gw_ns["METRICS"]["webui-internal"]["requests"] == 1 and gw_ns["METRICS"]["webui-internal"]["completion_tokens"] == 120

    sse_tail = b'data: {"choices":[],"usage":{"prompt_tokens":42,"completion_tokens":19}}\n\ndata: [DONE]\n'
    assert gw_ns["extract_tokens_from_tail"](sse_tail) == (42, 19)
    ndjson_tail = b'{"done":true,"prompt_eval_count":100,"eval_count":55}\n'
    assert gw_ns["extract_tokens_from_tail"](ndjson_tail) == (100, 55)

    # Error breakdown + backward-compatible load of older gateway_usage.json
    with tempfile.TemporaryDirectory() as td:
        old_usage = Path(td) / "gateway_usage.json"
        old_usage.write_text(json.dumps({
            "keys": {"legacy_key": {"requests": 5, "errors": 1, "rate_limited": 2, "prompt_tokens": 10, "completion_tokens": 20, "total_latency_s": 5.0}}
        }), encoding="utf-8")
        gw_ns["USAGE_FILE"] = old_usage
        gw_ns["load_existing_metrics"]()
        leg = gw_ns["METRICS"]["legacy_key"]
        assert leg["rate_limited_429"] == 2 and leg["err_4xx"] == 0 and leg["err_5xx"] == 0 and leg["err_disconnect"] == 0

    gw_ns["record_metric"](masked, 200, 1.25, "test-model", 100, 55)
    gw_ns["record_metric"](masked, 400, 0.2, "test-model")
    gw_ns["record_metric"](masked, 404, 0.1, "test-model")
    gw_ns["record_metric"](masked, 429, 0.1, "test-model")
    gw_ns["record_metric"](masked, 499, 100.0, "test-model")
    gw_ns["record_metric"](masked, 502, 0.5, "test-model")
    m_stat = gw_ns["METRICS"][masked]
    assert m_stat["requests"] == 6 and m_stat["errors"] == 4 and m_stat["rate_limited_429"] == 1 and m_stat["rate_limited"] == 1
    assert m_stat["err_4xx"] == 2 and m_stat["err_5xx"] == 1 and m_stat["err_disconnect"] == 1 and m_stat["completion_tokens"] == 55

    # Thinking injection helper: Auto passthrough, ON/OFF injection, and explicit client override preservation
    base_oai = json.dumps({"model": "m", "messages": [{"role": "user", "content": "hi"}], "chat_template_kwargs": {"custom_flag": 1}}).encode()
    base_oll = json.dumps({"model": "m", "prompt": "hi"}).encode()
    assert gw_ns["apply_thinking_default"]("/v1/chat/completions", base_oai, "Auto (Model Default)") == (base_oai, False)
    assert gw_ns["apply_thinking_default"]("/api/generate", base_oll, "Auto (Model Default)") == (base_oll, False)

    out_oai_on, inj_oai_on = gw_ns["apply_thinking_default"]("/v1/chat/completions", base_oai, "Thinking ON (Full Reasoning)")
    parsed_oai_on = json.loads(out_oai_on)
    assert inj_oai_on is True and parsed_oai_on["think"] is True and parsed_oai_on["chat_template_kwargs"] == {"custom_flag": 1, "enable_thinking": True}

    out_oai_off, inj_oai_off = gw_ns["apply_thinking_default"]("/v1/chat/completions", base_oai, "Thinking OFF (Fast Direct)")
    parsed_oai_off = json.loads(out_oai_off)
    assert inj_oai_off is True and parsed_oai_off["think"] is False and parsed_oai_off["chat_template_kwargs"] == {"custom_flag": 1, "enable_thinking": False}

    out_oll_on, inj_oll_on = gw_ns["apply_thinking_default"]("/api/chat", base_oll, "Thinking ON (Full Reasoning)")
    assert inj_oll_on is True and json.loads(out_oll_on)["think"] is True
    out_oll_off, inj_oll_off = gw_ns["apply_thinking_default"]("/api/generate", base_oll, "Thinking OFF (Fast Direct)")
    assert inj_oll_off is True and json.loads(out_oll_off)["think"] is False

    # Bug #2: Staged 3-attempt HTTP 400 fallback chain on /v1/chat/completions
    cands_oai = gw_ns["build_thinking_candidates"]("/v1/chat/completions", base_oai, "Thinking ON (Full Reasoning)")
    assert len(cands_oai) == 3
    s1, s2, s3 = json.loads(cands_oai[0]), json.loads(cands_oai[1]), cands_oai[2]
    assert s1["think"] is True and s1["chat_template_kwargs"] == {"custom_flag": 1, "enable_thinking": True}
    assert s2["think"] is True and "chat_template_kwargs" not in s2
    assert s3 == base_oai

    cands_oai_off = gw_ns["build_thinking_candidates"]("/v1/chat/completions", base_oai, "Thinking OFF (Fast Direct)")
    assert len(cands_oai_off) == 3 and json.loads(cands_oai_off[1])["think"] is False and "chat_template_kwargs" not in json.loads(cands_oai_off[1])
    assert cands_oai_off[2] == base_oai

    cands_oll = gw_ns["build_thinking_candidates"]("/api/chat", base_oll, "Thinking ON (Full Reasoning)")
    assert len(cands_oll) == 2 and json.loads(cands_oll[0])["think"] is True and cands_oll[1] == base_oll
    assert gw_ns["build_thinking_candidates"]("/v1/chat/completions", base_oai, "Auto (Model Default)") == [base_oai]

    # Client explicit overrides must NEVER be clobbered
    for ov_body in (
        {"model": "m", "messages": [], "think": False},
        {"model": "m", "messages": [], "reasoning_effort": "low"},
        {"model": "m", "messages": [], "chat_template_kwargs": {"enable_thinking": False}},
    ):
        raw_ov = json.dumps(ov_body).encode()
        assert gw_ns["build_thinking_candidates"]("/v1/chat/completions", raw_ov, "Thinking ON (Full Reasoning)") == [raw_ov]
        assert gw_ns["apply_thinking_default"]("/v1/chat/completions", raw_ov, "Thinking ON (Full Reasoning)") == (raw_ov, False)
    raw_oll_ov = json.dumps({"model": "m", "messages": [], "think": True}).encode()
    assert gw_ns["apply_thinking_default"]("/api/chat", raw_oll_ov, "Thinking OFF (Fast Direct)") == (raw_oll_ov, False)
    assert "stream=True" in snippets[1][1] and '"stream": true' in snippets[0][1]
    assert "allow_400_retry" in ns2["GATEWAY_CODE"] and "for idx, cand_body in enumerate(candidates):" in ns2["GATEWAY_CODE"]
    print("[PASS] Cell 2 & GATEWAY_CODE unit tests passed")

    # 8. Cell 3 unit tests (warm-up, no forced temperature=0.0, dual TTFT, exhausted thinking)
    assert ns3["fmt_bytes"](1024 ** 3) == "1.00 GB"
    assert ns3["fmt_int"](1234567) == "1,234,567"
    assert ns3["_fmt_gpu_metric"]("[N/A]", " W") == "-"
    assert ns3["_fmt_gpu_metric"]("45", " C") == "45 C"
    assert ns3["BENCHMARK_THINKING"] == "Auto (Follow Cell 1)"
    assert ns3["resolve_benchmark_think"]("Thinking ON", "Auto (Model Default)")[0] is True
    assert ns3["resolve_benchmark_think"]("Thinking OFF", "Thinking ON (Full Reasoning)")[0] is False
    assert ns3["resolve_benchmark_think"]("Auto (Follow Cell 1)", "Thinking OFF (Fast Direct)")[0] is False
    assert ns3["resolve_benchmark_think"]("Auto (Follow Cell 1)", "Auto (Model Default)")[0] is None
    assert '"temperature"' not in c3
    assert 'ev.get("error")' in c3 and "if not final_event:" in c3

    captured_reqs = []
    class FakeBenchResp:
        def __init__(self, lines):
            self._lines = list(lines)
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def __iter__(self): return iter(self._lines)
        def read(self): return b'{"done":true}'

    def fake_bench_urlopen(req, timeout=300):
        body = json.loads(req.data.decode("utf-8"))
        captured_reqs.append(body)
        if not body.get("stream"):
            return FakeBenchResp([])
        return FakeBenchResp([
            b'{"thinking":"step 1 ","response":"","done":false}\n',
            b'{"thinking":"step 2","response":"","done":false}\n',
            b'{"thinking":"","response":"Final answer","done":false}\n',
            b'{"done":true,"prompt_eval_count":20,"prompt_eval_duration":100000000,"eval_count":40,"eval_duration":500000000,"load_duration":5000000}\n',
        ])

    old_u3 = ns3["urllib"].request.urlopen
    ns3["urllib"].request.urlopen = fake_bench_urlopen
    try:
        with redirect_stdout(io.StringIO()):
            b_res = ns3["run_benchmark"]("demo:latest", 64, "Thinking ON", "Auto (Model Default)")
    finally:
        ns3["urllib"].request.urlopen = old_u3
    assert len(captured_reqs) == 2
    assert captured_reqs[0]["prompt"] == "Hi" and captured_reqs[0]["keep_alive"] == -1 and captured_reqs[0]["options"] == {"num_predict": 1}
    assert captured_reqs[1]["options"] == {"num_predict": 64} and "temperature" not in captured_reqs[1]["options"]
    assert captured_reqs[1]["think"] is True
    assert b_res["ok"] is True and b_res["warmup_ms"] is not None
    assert b_res["ttft_thinking_ms"] is not None and b_res["ttft_answer_ms"] is not None
    assert b_res["ttft_answer_ms"] >= b_res["ttft_thinking_ms"]
    assert b_res["thinking_chars"] == 13 and b_res["answer_chars"] == 12 and b_res["thinking_exhausted"] is False

    # Thinking-exhausted case (budget spent inside thinking without answer)
    def fake_exhausted_urlopen(req, timeout=300):
        body = json.loads(req.data.decode("utf-8"))
        if not body.get("stream"):
            return FakeBenchResp([])
        return FakeBenchResp([
            b'{"thinking":"deep reasoning only","response":"","done":false}\n',
            b'{"done":true,"prompt_eval_count":10,"prompt_eval_duration":50000000,"eval_count":32,"eval_duration":400000000,"load_duration":2000000}\n',
        ])
    ns3["urllib"].request.urlopen = fake_exhausted_urlopen
    try:
        with redirect_stdout(io.StringIO()):
            b_ex = ns3["run_benchmark"]("demo:latest", 32, "Auto (Follow Cell 1)", "Auto (Model Default)")
    finally:
        ns3["urllib"].request.urlopen = old_u3
    assert b_ex["ok"] is True and b_ex["ttft_thinking_ms"] is not None and b_ex["ttft_answer_ms"] is None and b_ex["thinking_exhausted"] is True

    # Inline <think>...</think> split across response chunks + queue-wait detection
    def fake_inline_and_queue_urlopen(req, timeout=300):
        body = json.loads(req.data.decode("utf-8"))
        if not body.get("stream"):
            return FakeBenchResp([])
        return FakeBenchResp([
            b'{"response":"<th","done":false}\n',
            b'{"response":"ink>plan A ","done":false}\n',
            b'{"response":"plan B</thi","done":false}\n',
            b'{"response":"nk>\\n\\nHello world","done":false}\n',
            b'{"done":true,"prompt_eval_count":40,"prompt_eval_duration":100000000,"eval_count":50,"eval_duration":500000000,"load_duration":1000000}\n',
        ])
    clock_ticks = iter([0.0, 0.05, 10.0, 15.0, 15.1, 15.2, 15.4, 15.6, 15.65])
    old_pc3 = ns3["time"].perf_counter
    ns3["urllib"].request.urlopen = fake_inline_and_queue_urlopen
    ns3["time"].perf_counter = lambda: next(clock_ticks)
    try:
        with redirect_stdout(io.StringIO()):
            b_in = ns3["run_benchmark"]("demo:latest", 64, "Thinking ON", "Auto (Model Default)")
    finally:
        ns3["urllib"].request.urlopen = old_u3
        ns3["time"].perf_counter = old_pc3
    assert b_in["ok"] is True and b_in["thinking_chars"] == 13 and b_in["answer_chars"] == 11
    assert b_in["ttft_thinking_ms"] is not None and b_in["ttft_answer_ms"] is not None
    assert b_in["ttft_answer_ms"] > b_in["ttft_thinking_ms"]
    assert b_in["concurrent_load"] is True and b_in["queue_wait_ms"] >= 4500.0 and b_in["compute_ttft_ms"] < 600.0

    # Inline <think> exhausted without closing </think>
    def fake_inline_exhausted_urlopen(req, timeout=300):
        body = json.loads(req.data.decode("utf-8"))
        if not body.get("stream"):
            return FakeBenchResp([])
        return FakeBenchResp([
            b'{"response":"<think>still reasoning","done":false}\n',
            b'{"done":true,"prompt_eval_count":10,"prompt_eval_duration":50000000,"eval_count":32,"eval_duration":400000000,"load_duration":1000000}\n',
        ])
    ns3["urllib"].request.urlopen = fake_inline_exhausted_urlopen
    try:
        with redirect_stdout(io.StringIO()):
            b_in_ex = ns3["run_benchmark"]("demo:latest", 32, "Thinking ON", "Auto (Model Default)")
    finally:
        ns3["urllib"].request.urlopen = old_u3
    assert b_in_ex["ok"] is True and b_in_ex["thinking_chars"] == 15 and b_in_ex["answer_chars"] == 0 and b_in_ex["thinking_exhausted"] is True

    buf3 = io.StringIO()
    with redirect_stdout(buf3):
        ns3["render_report"]("Telemetry", "Snapshot", [("Service Health", [("Ollama", ("ONLINE", "ok"))])])
    assert "[ONLINE]" in buf3.getvalue() and "<div" not in buf3.getvalue()
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "sample.log"
        p.write_text("\n".join(f"line {i}" for i in range(50)), encoding="utf-8")
        assert len(ns3["read_tail"](p, 10).splitlines()) == 10
    assert ns3["OPENWEBUI_API"] == "http://127.0.0.1:3000"
    assert "openwebui_backup_status.json" in c3 and "openwebui_server.log" in c3
    assert '"webui-internal"' in c3
    print("[PASS] Cell 3 unit tests passed")

    print("\nALL VALIDATIONS PASSED.")


if __name__ == "__main__":
    try:
        main()
    except AssertionError as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        sys.exit(1)
