# Contributing

Thank you for your interest in improving **Bamboysan LLM Runtime COLAB**.

## Guidelines

1. Keep the notebook clean, deterministic, and icon-free (strict ASCII only; no emojis or inline SVG icons).
2. Never commit personal credentials, tokens, or saved Colab cell outputs containing execution metadata.
3. Run the automated validation suite before opening a pull request:

```bash
python scripts/validate_notebook.py
```

4. Ensure all Colab `#@param` definitions remain valid and well-documented.
