"""Pre-release smoke test: run a real extraction with ``posturecollect`` and
check that it produced parquet files.

    python scripts/smoke_test.py
    python scripts/smoke_test.py --include macadmins endoflife

It runs ``posturecollect --include <sources> --record-hosts`` into a temporary
directory, so every line of its output (log, summary table, recorded hosts) is
shown as it happens. Afterwards it lists every parquet file with its size and
row count, and checks that:

- ``posturecollect`` exited cleanly, which means no table failed (a source
  whose credentials are missing fails, so a missing secret is loud);
- every source produced at least one readable, non-empty parquet file.

A single empty table writes no file, so the check is per source, not per table.
The directory is deleted when the script ends, whatever the result, so no
extracted data is left behind.

Credentials come from the environment, exactly as for ``posturecollect``. The
script never prints the environment.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

DEFAULT_SOURCES = [
    "macadmins",
    "endoflife",
    "cloudflare",
    "github",
    "uptimerobot",
    "sonarcloud",
    "healthchecks",
    "aikido",
    "docker",
    "mailgun",
]

POSTURECOLLECT = [sys.executable, "-m", "posture.cli"]


def _size(num_bytes: int) -> str:
    size = float(num_bytes)
    for unit in ("B", "KiB", "MiB", "GiB"):
        if size < 1024 or unit == "GiB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    raise AssertionError("unreachable")


def _expected_files(sources: list[str]) -> dict[str, set[str]]:
    """Parquet file names each source would write, from ``--dry-run``.

    Taken from posture itself rather than guessed from a prefix, because one
    source name can start another's (``crowdstrike`` and ``crowdstrike_cspm``).
    ``--dry-run`` sends no request.
    """
    result = subprocess.run(
        [*POSTURECOLLECT, "--dry-run", "--include", *sources],
        capture_output=True,
        text=True,
        check=True,
    )
    expected: dict[str, set[str]] = {source: set() for source in sources}
    for line in result.stdout.splitlines():
        source, _, resource = line.strip().partition(".")
        if source in expected:
            expected[source].add(f"{source}_{resource}.parquet")
    return expected


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument(
        "--include",
        nargs="+",
        default=DEFAULT_SOURCES,
        metavar="SOURCE",
        help="sources to extract (default: %(default)s)",
    )
    args = parser.parse_args(argv)

    expected = _expected_files(args.include)
    output = Path(tempfile.mkdtemp(prefix="posture-smoke-"))
    problems: list[str] = []
    try:
        print(f"posturecollect --include {' '.join(args.include)} --record-hosts\n")
        sys.stdout.flush()
        run = subprocess.run(
            [
                *POSTURECOLLECT,
                "--include",
                *args.include,
                "--record-hosts",
                "--output",
                str(output),
            ],
            check=False,
        )
        if run.returncode != 0:
            problems.append(f"posturecollect exited with status {run.returncode}")

        print("\nParquet files written:\n")
        print(f"{'file':<56}{'rows':>12}{'size':>12}")
        total_bytes = 0
        usable: set[str] = set()
        for path in sorted(output.rglob("*.parquet")):
            size = path.stat().st_size
            total_bytes += size
            try:
                rows = pq.ParquetFile(path).metadata.num_rows
            except (pa.ArrowException, OSError) as exc:
                problems.append(f"{path.name} is not readable parquet: {exc}")
                print(f"{path.name:<56}{'unreadable':>12}{_size(size):>12}")
                continue
            if size > 0 and rows > 0:
                usable.add(path.name)
            print(f"{path.name:<56}{rows:>12,}{_size(size):>12}")
        print(f"\n{len(usable)} usable file(s), {_size(total_bytes)} in total")

        for source in args.include:
            if not expected[source] & usable:
                problems.append(f"{source}: no non-empty parquet file was written")
    finally:
        shutil.rmtree(output, ignore_errors=True)
        print(f"Deleted {output}")

    if problems:
        print("\nSMOKE TEST FAILED")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print(f"\nSMOKE TEST PASSED: {len(args.include)} source(s) extracted")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
