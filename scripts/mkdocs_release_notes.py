"""MkDocs hook: build the Release notes page from docs/release-notes/.

Each release that needs notes gets one file, docs/release-notes/<version>.md,
with headings at level 3 or below and absolute links. The same file is put at
the top of the GitHub release by .github/workflows/publish.yml.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any


def _version_key(path: Path) -> tuple[int, ...]:
    return tuple(int(part) for part in path.stem.split("."))


def on_page_markdown(markdown: str, *, page: Any, config: Any, **_: Any) -> str:
    if page.file.src_uri != "release-notes.md":
        return markdown
    notes = Path(config["docs_dir"]) / "release-notes"
    sections = [
        f"## {path.stem}\n\n{path.read_text(encoding='utf-8')}"
        for path in sorted(notes.glob("*.md"), key=_version_key, reverse=True)
    ]
    return "\n".join([markdown, *sections])
