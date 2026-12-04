# Development

```bash
pip install -e ".[dev]"
pytest
ruff check src tests
black src tests
```

This repo ships a pre-commit hook (`.githooks/pre-commit`) that regenerates
`docs/collectors/index.md`, `docs/collectors/*.md` and `docs/storage/*.md` via `scripts/build_schema.py` before
every commit, so those generated docs never drift from `catalog()`. Enable it
once per clone:

```bash
git config core.hooksPath .githooks
```
