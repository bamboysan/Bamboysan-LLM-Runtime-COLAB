#!/usr/bin/env python3
"""Automated validation and unit test suite for Bamboysan_LLM_Runtime_COLAB.ipynb."""

import ast
import collections
import datetime
import hashlib
import io
import json
import sys
import tempfile
import time
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NOTEBOOK_PATH = ROOT / "Bamboysan_LLM_Runtime_COLAB.ipynb"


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
    nb = json.loads(NOTEBOOK_PATH.read_text(encoding="utf-8"))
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
        "qwen3:8b", "llama3:latest", "qwen4", "ultronforge", "sc117", "bamboyid",
        "- Ollama API (OpenAI-Compatible)", "(URL Tunnel / LibreChat)",
        "v2.1", "v2.0", "APP_VERSION", "APP_BRAND", "/2.1",
        "render_panel", "display(HTML", "<style>", "import html",
        "raise SystemExit"
    ):
        assert forbidden.lower() not in full_text.lower(), f"Forbidden token found: {forbidden}"
    assert "Bamboysan LLM Runtime COLAB" in full_text
    print("[PASS] Branding, no-version, no-HTML-UI, and forbidden-remnant checks passed")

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

    # 5. Colab #@param syntax checks
    validate_colab_params(c1, "Cell 1")
    validate_colab_params(c2, "Cell 2")
    validate_colab_params(c3, "Cell 3")

    # 6. Cell 1 unit tests (including Coding Agent / Chat Bot / Custom presets)
    assert ns1["DOWNLOAD_MODELS"] == "" and ns1["HF_TOKEN_INPUT"] == "" and ns1["MODEL_ALIAS"] == "" and ns1["REMOVE_OLLAMA_MODELS"] == ""
    assert ns1["resolve_fixed_context"]() is None
    assert ns1["KV_CACHE_TYPE"] == "q8_0"
    assert "repeat_last_n" in ns1["MANAGED_PARAM_KEYS"]
    assert "num_predict" in ns1["MANAGED_PARAM_KEYS"]
    assert "num_thread" in ns1["MANAGED_PARAM_KEYS"]
    assert ns1["detect_physical_cpu_cores"]() >= 1
    assert ns1["parse_int"]("64.0", "REPEAT_LAST_N") == 64
    assert ns1["parse_int"]("16,384", "DEFAULT_CONTEXT_LENGTH") == 16384

    ns1["FLASH_ATTENTION"] = False
    ns1["KV_CACHE_TYPE"] = "q8_0"
    env_guarded = ns1["build_ollama_env"]({"models": Path("/tmp/m")}, None)
    assert env_guarded["OLLAMA_FLASH_ATTENTION"] == "1"
    ns1["FLASH_ATTENTION"] = True

    bp, preset = ns1["get_base_params"]()
    assert preset == "Coding Agent" and bp["num_thread"] >= 1
    assert bp["temperature"] == 0.15 and bp["top_p"] == 0.85 and bp["top_k"] == 30
    assert bp["min_p"] == 0.05 and bp["repeat_penalty"] == 1.05 and bp["repeat_last_n"] == 64 and bp["num_predict"] == -1

    ns1["PARAMETER_PRESET"] = "Chat Bot"
    bp_chat, preset_chat = ns1["get_base_params"]()
    assert preset_chat == "Chat Bot"
    assert bp_chat["temperature"] == 0.7 and bp_chat["top_p"] == 0.9 and bp_chat["top_k"] == 40
    assert bp_chat["min_p"] == 0.05 and bp_chat["repeat_penalty"] == 1.12 and bp_chat["repeat_last_n"] == 256

    ns1["PARAMETER_PRESET"] = "Custom (Manual)"
    ns1["TEMPERATURE"] = 0.42
    ns1["REPEAT_LAST_N"] = "128"
    bp_custom, preset_custom = ns1["get_base_params"]()
    assert preset_custom == "Custom (Manual)"
    assert bp_custom["temperature"] == 0.42 and bp_custom["repeat_last_n"] == 128

    ns1["REPEAT_LAST_N"] = "-5"
    try:
        ns1["get_base_params"]()
        raise AssertionError("Expected RuntimeSetupError for REPEAT_LAST_N=-5")
    except ns1["RuntimeSetupError"]:
        pass
    ns1["REPEAT_LAST_N"] = "64"
    ns1["PARAMETER_PRESET"] = "Coding Agent"

    ns1["MAX_OUTPUT_TOKENS"] = "0"
    try:
        ns1["get_base_params"]()
        raise AssertionError("Expected RuntimeSetupError for MAX_OUTPUT_TOKENS=0")
    except ns1["RuntimeSetupError"]:
        pass
    ns1["MAX_OUTPUT_TOKENS"] = "4096"
    assert ns1["get_base_params"]()[0]["num_predict"] == 4096
    ns1["MAX_OUTPUT_TOKENS"] = "-1"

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
            "general.architecture": "gemma3",
            "clip.vision.context_length": 2048,
            "gemma3.context_length": 131072,
            "gemma3.block_count": 48,
            "gemma3.attention.head_count_kv": 8,
            "gemma3.attention.key_length": 128,
        }
    }
    assert ns1["native_context_from_show"](show_mm) == 131072
    assert ns1["resolve_num_ctx"](131072, None) == 131072
    assert ns1["resolve_num_ctx"](32768, 65536) == 32768

    fit_ok = ns1["analyze_vram_fit"](8 * 1024**3, show_mm, 16384, 131072, 40 * 1024**3, "f16", 1)
    assert fit_ok["status"] == "FIT" and fit_ok["badge"] == ("GPU FIT", "ok")
    fit_over = ns1["analyze_vram_fit"](28 * 1024**3, show_mm, 131072, 131072, 40 * 1024**3, "f16", 1)
    assert fit_over["status"] == "OVER_VRAM" and "q8_0" in fit_over["recommendation"]
    fit_heavy = ns1["analyze_vram_fit"](31 * 1024**3, show_mm, 16384, 131072, 22 * 1024**3, "f16", 1)
    assert fit_heavy["status"] == "OVER_VRAM" and fit_heavy["recommendation"] == ""

    for raw, expected in [
        ("model:tag", {"type": "ollama", "tag": "model:tag"}),
        ("ollama pull llama3.1:8b", {"type": "ollama", "tag": "llama3.1:8b"}),
        ("hf.co/bartowski/Test-GGUF", {"type": "hf_repo", "repo_id": "bartowski/Test-GGUF", "quant": None}),
        ("hf.co/bartowski/Test-GGUF:Q8_0", {"type": "hf_repo", "repo_id": "bartowski/Test-GGUF", "quant": "Q8_0"}),
        ("https://huggingface.co/unsloth/Test-GGUF/tree/main/UD-Q4_K_XL", {"type": "hf_repo", "repo_id": "unsloth/Test-GGUF", "quant": "UD-Q4_K_XL"}),
        ("https://huggingface.co/u/r/blob/main/m-Q6_K.gguf?download=true", {"type": "hf_file", "repo_id": "u/r", "revision": "main", "file": "m-Q6_K.gguf"}),
        ("https://huggingface.co/Qwen/Test-7B/blob/main/model.safetensors", {"type": "hf_safetensors", "repo_id": "Qwen/Test-7B", "revision": "main", "quant": None}),
        ("https://huggingface.co/Qwen/Test-7B/tree/fp16", {"type": "hf_repo", "repo_id": "Qwen/Test-7B", "quant": None, "revision": "fp16"}),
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
    assert "port_listening(LIBRECHAT_PORT)" in c2 and "wait_for_local_port(LIBRECHAT_PORT, timeout=1)" not in c2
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
    snippets = ns2["build_client_snippets"]("https://api.domain.com", "sk-test123", "my-model:latest")
    assert len(snippets) == 3 and "OpenAI(" in snippets[1][1]

    gw_tree = ast.parse(ns2["GATEWAY_CODE"])
    pure_funcs = {"mask_key", "record_metric", "check_rate_limit", "extract_tokens_from_tail"}
    gw_ns = {
        "hashlib": hashlib,
        "json": json,
        "time": time,
        "datetime": datetime.datetime,
        "deque": collections.deque,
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
    assert gw_ns["check_rate_limit"]("k1")[0] is True
    assert gw_ns["check_rate_limit"]("k1")[0] is True
    assert gw_ns["check_rate_limit"]("k1")[0] is False

    sse_tail = b'data: {"choices":[],"usage":{"prompt_tokens":42,"completion_tokens":19}}\n\ndata: [DONE]\n'
    assert gw_ns["extract_tokens_from_tail"](sse_tail) == (42, 19)
    ndjson_tail = b'{"done":true,"prompt_eval_count":100,"eval_count":55}\n'
    assert gw_ns["extract_tokens_from_tail"](ndjson_tail) == (100, 55)
    gw_ns["record_metric"](masked, 200, 1.25, "test-model", 100, 55)
    assert gw_ns["METRICS"][masked]["requests"] == 1 and gw_ns["METRICS"][masked]["completion_tokens"] == 55
    print("[PASS] Cell 2 & GATEWAY_CODE unit tests passed")

    # 8. Cell 3 unit tests
    assert ns3["fmt_bytes"](1024 ** 3) == "1.00 GB"
    assert ns3["fmt_int"](1234567) == "1,234,567"
    assert ns3["_fmt_gpu_metric"]("[N/A]", " W") == "-"
    assert ns3["_fmt_gpu_metric"]("45", " C") == "45 C"
    assert 'ev.get("error")' in c3 and "if not final_event:" in c3
    buf3 = io.StringIO()
    with redirect_stdout(buf3):
        ns3["render_report"]("Telemetry", "Snapshot", [("Service Health", [("Ollama", ("ONLINE", "ok"))])])
    assert "[ONLINE]" in buf3.getvalue() and "<div" not in buf3.getvalue()
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "sample.log"
        p.write_text("\n".join(f"line {i}" for i in range(50)), encoding="utf-8")
        assert len(ns3["read_tail"](p, 10).splitlines()) == 10
    print("[PASS] Cell 3 unit tests passed")

    print("\nALL VALIDATIONS PASSED.")


if __name__ == "__main__":
    try:
        main()
    except AssertionError as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        sys.exit(1)
