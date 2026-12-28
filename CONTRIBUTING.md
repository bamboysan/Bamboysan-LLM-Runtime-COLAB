# Contributing

Thank you for your interest in improving **Bamboysan LLM Runtime COLAB**.

## Repository Structure

The Google Colab notebook (`Bamboysan_LLM_Runtime_COLAB.ipynb`) is generated deterministically from modular source files under `src/colab_runtime/`:

- `src/colab_runtime/cell0_overview.md` -- Cell 0 Markdown overview
- `src/colab_runtime/cell1_engine.py` -- Cell 1 Ollama Engine & Model Manager
- `src/colab_runtime/cell2_gateway.py` -- Cell 2 Service Gateway (API Gateway, Open WebUI, LibreChat, Dual Mode, Tunnels)
- `src/colab_runtime/cell3_diagnostics.py` -- Cell 3 Telemetry, Benchmark & Diagnostics

## Contributor Workflow

1. Edit the relevant source file(s) under `src/colab_runtime/` (do not hand-edit `Bamboysan_LLM_Runtime_COLAB.ipynb` directly).
2. Keep all notebook source files strictly pure ASCII (`ord(ch) <= 127`), icon-free (no emojis or inline `<svg>`), and free of accidental double-tilde GFM strikethroughs on markdown / `#@markdown` lines.
3. Never commit personal credentials, tokens, or saved Colab cell outputs.
4. Rebuild the single-file notebook and verify everything passes before opening a pull request:

```bash
python scripts/build_notebook.py
python scripts/build_notebook.py --check
python scripts/validate_notebook.py
```

5. Ensure all Colab `#@param` definitions remain valid and well-documented.
