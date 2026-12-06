"""Bump the patch version of a Python package in every place the repo keeps it.

Looks for the version in pyproject.toml, setup.py and the package's __init__.py, requires them to agree,
and raises the patch number by one (0.3.1 -> 0.3.2). Tests that assert the version (`__version__ == "x.y.z"`)
are updated too, so the bump does not break them. Used by the dependabot-version-bump workflow so a
Dependabot merge to main publishes a new release instead of failing on a version that already exists.

    python bump_version.py [--root DIR] [--base DIR] [--check-pypi PACKAGE]

--base: the checkout of the base branch. If the version under --root already differs from it, a bump has
been made, so nothing is changed (stops a second bump when Dependabot rebases the branch).

--check-pypi PACKAGE: fetch the published version from PyPI. If local <= published, bump automatically.
If local is already ahead, print a message and exit without changing anything. Use this locally before
pushing to avoid CI failing on a version that already exists on PyPI.
"""

import argparse
import json
import re
import sys
import urllib.request
from pathlib import Path

VERSION = r"\d+\.\d+\.\d+"
INIT = "__init__.py"
PATTERNS = {
    "pyproject.toml": re.compile(rf'^(version\s*=\s*")({VERSION})(")', re.MULTILINE),
    "setup.py": re.compile(rf'(\bversion\s*=\s*")({VERSION})(")'),
    INIT: re.compile(rf'^(__version__\s*=\s*")({VERSION})(")', re.MULTILINE),
}
TEST_ASSERTION = re.compile(rf'(__version__\s*==\s*")({VERSION})(")')


def version_files(root: Path) -> list[tuple[Path, re.Pattern]]:
    found = [(root / name, pat) for name, pat in PATTERNS.items() if name != INIT and (root / name).is_file()]
    found += [(p, PATTERNS[INIT]) for p in sorted(root.glob(f"*/{INIT}")) + sorted(root.glob(f"src/*/{INIT}"))]
    return [(p, pat) for p, pat in found if pat.search(p.read_text(encoding="utf-8"))]


def read_versions(root: Path) -> dict[Path, str]:
    return {p: pat.search(p.read_text(encoding="utf-8")).group(2) for p, pat in version_files(root)}


def single_version(versions: dict[Path, str], where: str) -> str:
    if not versions:
        raise SystemExit(f"bump_version: no version found under {where}")
    if len(set(versions.values())) != 1:
        raise SystemExit(f"bump_version: versions disagree under {where}: " + ", ".join(f"{p.name}={v}" for p, v in versions.items()))
    return next(iter(versions.values()))


def pypi_version(package: str) -> str:
    url = f"https://pypi.org/pypi/{package}/json"
    with urllib.request.urlopen(url) as resp:
        return json.load(resp)["info"]["version"]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--base", type=Path)
    ap.add_argument("--check-pypi", metavar="PACKAGE")
    args = ap.parse_args()

    current = single_version(read_versions(args.root), str(args.root))

    if args.check_pypi:
        from packaging.version import Version
        published = pypi_version(args.check_pypi)
        if Version(current) > Version(published):
            print(f"local={current}  published={published} — already ahead, nothing to do")
            return
        print(f"local={current}  published={published} — bumping")

    if args.base and single_version(read_versions(args.base), str(args.base)) != current:
        print(f"version {current} already differs from the base branch; nothing to do")
        return
    major, minor, patch = map(int, current.split("."))
    new = f"{major}.{minor}.{patch + 1}"
    for path, pat in version_files(args.root):
        path.write_text(pat.sub(rf"\g<1>{new}\g<3>", path.read_text(encoding="utf-8"), count=1), encoding="utf-8", newline="\n")
    for path in sorted((args.root / "tests").rglob("*.py")):
        text = path.read_text(encoding="utf-8")
        updated = TEST_ASSERTION.sub(lambda m: m.group(0).replace(current, new) if m.group(2) == current else m.group(0), text)
        if updated != text:
            path.write_text(updated, encoding="utf-8", newline="\n")
    print(f"{current} -> {new}")


if __name__ == "__main__":
    main()
