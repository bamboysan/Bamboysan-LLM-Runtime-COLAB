#!/usr/bin/env python3
"""Deterministic single-file .ipynb bundler for Bamboysan LLM Runtime COLAB.

Compiles modular source files under src/colab_runtime/ into a self-contained
4-cell Google Colab notebook (Bamboysan_LLM_Runtime_COLAB.ipynb).

Usage:
    python scripts/build_notebook.py           # Build/overwrite notebook
    python scripts/build_notebook.py --check   # Verify notebook matches src/
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "src" / "colab_runtime"
OUT_NB = ROOT / "Bamboysan_LLM_Runtime_COLAB.ipynb"

CELL_SPECS = (
    ("cell0_overview.md", "markdown", {"id": "bamboysan_overview_00"}),
    ("cell1_engine.py", "code", {"id": "bamboysan_ollama_engine_01", "cellView": "form"}),
    ("cell2_gateway.py", "code", {"id": "bamboysan_service_gateway_02", "cellView": "form"}),
    ("cell3_diagnostics.py", "code", {"id": "bamboysan_telemetry_03", "cellView": "form"}),
)


def to_source_lines(text):
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = normalized.splitlines(keepends=True)
    if lines and lines[-1].endswith("\n"):
        lines[-1] = lines[-1][:-1]
    return lines


def verify_ascii_and_markdown(filename, cell_type, text):
    bad = [(i, ch, hex(ord(ch))) for i, ch in enumerate(text) if ord(ch) > 127]
    if bad:
        raise ValueError(f"{filename}: non-ASCII characters detected: {bad[:5]}")
    if "<svg" in text.lower():
        raise ValueError(f"{filename}: inline <svg> is not allowed")
    for ln_no, ln in enumerate(text.splitlines(), 1):
        is_md = (cell_type == "markdown") or ln.lstrip().startswith("#@markdown")
        if is_md and not ln.strip().startswith(("```", "~~~")):
            if ln.count("~") >= 2:
                raise ValueError(
                    f"{filename}:{ln_no}: line contains >= 2 '~' (accidental GFM strikethrough): {ln}"
                )


def build_notebook_dict(src_dir=SRC_DIR):
    cells = []
    for filename, cell_type, metadata in CELL_SPECS:
        src_path = Path(src_dir) / filename
        if not src_path.exists():
            raise FileNotFoundError(f"Missing cell source file: {src_path}")
        text = src_path.read_text(encoding="utf-8")
        verify_ascii_and_markdown(filename, cell_type, text)
        cell = {
            "cell_type": cell_type,
            "metadata": dict(metadata),
            "source": to_source_lines(text),
        }
        if cell_type == "code":
            cell["execution_count"] = None
            cell["outputs"] = []
        cells.append(cell)

    return {
        "nbformat": 4,
        "nbformat_minor": 0,
        "metadata": {
            "colab": {
                "provenance": [],
                "machine_shape": "hm",
            },
            "kernelspec": {
                "name": "python3",
                "display_name": "Python 3",
            },
            "language_info": {
                "name": "python",
            },
            "accelerator": "GPU",
        },
        "cells": cells,
    }


def build_notebook_text(src_dir=SRC_DIR):
    nb = build_notebook_dict(src_dir=src_dir)
    return json.dumps(nb, indent=2, ensure_ascii=True) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Bundle src/colab_runtime/* into Bamboysan_LLM_Runtime_COLAB.ipynb.")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify that Bamboysan_LLM_Runtime_COLAB.ipynb is strictly in sync with src/colab_runtime/.",
    )
    args = parser.parse_args(argv)

    expected = build_notebook_text()
    if args.check:
        if not OUT_NB.exists():
            print(f"[FAIL] Missing notebook: {OUT_NB}. Run: python scripts/build_notebook.py", file=sys.stderr)
            return 1
        actual = OUT_NB.read_text(encoding="utf-8").replace("\r\n", "\n")
        if actual != expected:
            print(
                f"[FAIL] {OUT_NB.name} is out of sync with src/colab_runtime/.\n"
                "Run: python scripts/build_notebook.py",
                file=sys.stderr,
            )
            return 1
        print(f"[PASS] {OUT_NB.name} is strictly in sync with src/colab_runtime/ ({len(expected):,} bytes)")
        return 0

    OUT_NB.write_bytes(expected.encode("utf-8"))
    print(f"[BUILD] Written {OUT_NB} ({OUT_NB.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        sys.exit(1)
