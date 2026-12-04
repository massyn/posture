# Development

For contributors changing posture itself.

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

## Checks before you push

CI runs these on every push and pull request, so run them locally first:

```bash
python -m ruff check src/ tests/
python -m black --check src/ tests/
pytest
```

Build the documentation site with `mkdocs build --strict`, which fails on a broken link. Install the tools with `pip install --require-hashes --only-binary :all: -r requirements-docs.txt`.

## Version bumps

The version lives in three places, and a bump changes all three in the same commit:

- `version` in `pyproject.toml`
- `__version__` in `src/posture/__init__.py`
- the hardcoded string in `tests/test_posture.py::test_version`

A bump is a semver increment: raising the minor version resets the patch to zero. Bump the version only when the change should ship to PyPI. CI-only and docs-only changes do not need one. CI fails if the three places disagree, and skips the publish step when the version is not above the one on PyPI.

## Related pages

- [Architecture](../ARCHITECTURE.md) for the design decisions.
- [Writing credentials runbooks](../contributing-credentials.md) for the shape of the setup pages.
- [Collector implementation notes](../implementation-notes.md) for per-source mechanics.
