"""``posturecollect``: extract every table from every registered posture
collector and write it to parquet.

    posturecollect
    posturecollect --include crowdstrike endoflife
    posturecollect --include crowdstrike.hosts --exclude endoflife
    posturecollect --also endoflife macadmins
    posturecollect --output ./data --history
    posturecollect --include qualys --debug
    posturecollect --thread 5
    posturecollect --env .env.nonprod
    posturecollect --catalog --include qualys
    posturecollect --variables --include qualys
    posturecollect --schema crowdstrike.hosts
    posturecollect --dry-run --exclude qualys
    posturecollect --record-hosts --include okta
    posturecollect --version

By default, every registered source with all of its required environment
variables set is collected (``catalog(filter="environment")`` — a no-auth
source, e.g. ``endoflife``/``macadmins``, is never picked up here since it
has nothing to check). ``--include`` overrides that entirely: only the named
source(s) are collected, unconditionally — this is the one way to reach a
no-auth source, or to run a single source regardless of what's configured.
``--also`` adds its entries to whichever set applies, also regardless of
environment variables — the way to collect the configured sources and a
no-auth source in one run. ``--exclude`` then removes entries from the
result. All three take ``<source>`` or ``<source>.<resource>`` entries, and
fall back to the ``POSTURE_INCLUDE``/``POSTURE_ALSO``/``POSTURE_EXCLUDE``
environment variables (comma- or space-separated) — see
``posture._selection``.

Every resource of every selected source is streamed page-by-page
(``Collector.collect_page()``) straight into a parquet file via
``pyarrow.parquet.ParquetWriter``, one row group per page — peak memory is
bounded to a single page, never the whole resource. Each file is written to
a ``.tmp`` sibling and renamed into place only once every page has been
written successfully, so a failure partway through a resource never leaves
a truncated file behind; the previous run's file (if any) is left untouched
in that case.

Output layout under ``--output`` (else the ``POSTURE_OUTPUT`` environment
variable, which can live in ``.env``, else ``./output``), one file per
``<source>_<resource>``:

- default: ``<output>/<source>_<resource>.parquet`` (overwritten every run)
- ``--history`` (or ``POSTURE_HISTORY=true``):
  ``<output>/<source>_<resource>/<YYYY.MM.DD>.parquet`` (one
  dated snapshot per day, overwritten if run again the same day)

Additional storage backends activate automatically when their required
environment variables are present and fan out alongside the local write:

- **Postgres** (``POSTURE_POSTGRES_DSN`` or the host/dbname/user/password
  set): each page is written to a Postgres table as it arrives.
- **BigQuery** (``POSTURE_BIGQUERY_PROJECT_ID`` + ``POSTURE_BIGQUERY_DATASET_ID``):
  each page is streamed to BigQuery as it arrives.
- **Snowflake** (``POSTURE_SNOWFLAKE_ACCOUNT``, ``POSTURE_SNOWFLAKE_DATABASE``,
  ``POSTURE_SNOWFLAKE_SCHEMA``, ``POSTURE_SNOWFLAKE_AUTHENTICATOR``): same.
- **S3** (``POSTURE_S3_BUCKET``): the completed local parquet file is uploaded
  to S3 after the local write finishes. The key mirrors the local path relative
  to the output directory, optionally under ``POSTURE_S3_PREFIX``.

All three database backends honour ``--mode`` (or ``POSTURE_MODE``, default
``append``): ``append`` inserts new rows alongside existing ones;
``truncate`` deletes the current tenancy's rows first. Local parquet and S3
always overwrite the target file — mode does not apply to them.

Every upload to a backend is logged, whether it succeeds or fails. A failed
or misconfigured backend marks the table as failed, without stopping the
other backends.

A failure on one source or resource is logged and does not stop the rest of
the run — ``main()`` returns a non-zero exit code if anything failed, so a
scheduler can still detect a partial run without losing the sources that
did succeed.

Sources are collected concurrently, ``--thread`` (else the
``POSTURE_THREAD`` environment variable, else 3) at a time —
each source gets its own ``CCM`` instance and writes only to its own
``<source>_<resource>.parquet`` file(s), so sources share no mutable state
and can safely run in parallel. Resources within one source are still
collected serially.

Credentials and other settings come from environment variables, loaded from
``.env`` (searched for from the current directory upwards) when ``posture`` is
imported. ``--env PATH`` uses that file instead: every variable the default
``.env`` set is removed before ``PATH`` is loaded, so a source configured
only in ``.env`` isn't silently collected during, say, a non-production run.
Variables already set in the shell still take precedence over either file.

Output is always UTF-8 with LF line endings, whatever the platform's
defaults. On Windows, Python otherwise encodes stdout/stderr as the ANSI code
page (e.g. cp1252) and ends lines with CRLF whenever they aren't a real
console (a pipe, a file, a recorder's pseudo-terminal): a UTF-8 reader shows
garbage for any non-ASCII text, a character the code page can't encode
(vendor text in a log message) raises instead of printing, and the stray
carriage return ends up in captured or piped output. A Windows console still
starts each line in the first column on a bare LF.

``--catalog``, ``--variables``, ``--schema`` and ``--dry-run`` print a
listing and exit without collecting anything (see ``posture._inspect``).
``--catalog`` and ``--variables`` describe every registered source, narrowed
by ``--include``/``--also``/``--exclude``; ``--schema SOURCE.RESOURCE`` lists one
table's columns and types; ``--dry-run`` lists the ``source.resource`` tables
a real run would collect with the same environment and flags.
"""

from __future__ import annotations

import argparse
import io
import logging
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq
from dotenv import load_dotenv

import posture
from posture import CCM
from posture._egress import HostRecorder
from posture._inspect import (
    catalog_lines,
    dry_run_lines,
    schema_lines,
    variables_lines,
)
from posture._selection import select_tables, split_list
from posture.exceptions import PostureError, StorageConfigError, StorageWriteError
from posture.storage.parquet import arrow_schema

logger = logging.getLogger("posture.cli")

#: Table-based backends auto-activated by their env vars.
_TABLE_BACKENDS = ("postgres", "bigquery", "snowflake")

#: Object-storage backends auto-activated by their env vars.
_OBJECT_BACKENDS = ("s3", "gcs")

_ARG_FLAGS = {
    "include": "--include",
    "also": "--also",
    "exclude": "--exclude",
    "output": "--output",
    "history": "--history",
    "debug": "--debug",
    "thread": "--thread",
    "env": "--env",
    "dry_run": "--dry-run",
    "mode": "--mode",
}

_TRUE_VALUES = {"1", "true", "yes", "on"}
_FALSE_VALUES = {"0", "false", "no", "off"}

#: metavar shared by the --include/--also/--exclude selection flags.
_SELECTION_METAVAR = "SOURCE[.RESOURCE]"


def _env_bool(env_var: str, value: str) -> bool:
    """Parse a boolean environment variable, case-insensitively. Anything
    outside the accepted spellings exits rather than silently guessing."""
    lowered = value.strip().lower()
    if lowered in _TRUE_VALUES:
        return True
    if lowered in _FALSE_VALUES:
        return False
    raise SystemExit(
        f"{env_var}={value!r} is not a boolean; use one of "
        f"{', '.join(sorted(_TRUE_VALUES | _FALSE_VALUES))}"
    )


def _env_positive_int(env_var: str, value: str) -> int:
    """Parse a positive integer environment variable, exiting on anything
    else rather than silently falling back to the default."""
    try:
        number = int(value.strip())
    except ValueError:
        number = 0
    if number < 1:
        raise SystemExit(f"{env_var}={value!r} is not a positive integer")
    return number


def _env_mode(env_var: str, value: str) -> str:
    lowered = value.strip().lower()
    if lowered in ("append", "truncate"):
        return lowered
    raise SystemExit(f"{env_var}={value!r} is not valid; use 'append' or 'truncate'")


#: Arguments that fall back to an environment variable (which may come from
#: .env or --env's file) before their built-in default: name -> (env var,
#: default, parser for the variable's string value). Resolved after --env has
#: swapped the env file in.
_ENV_DEFAULTS: dict[str, tuple[str, Any, Any]] = {
    "include": ("POSTURE_INCLUDE", None, split_list),
    "also": ("POSTURE_ALSO", None, split_list),
    "exclude": ("POSTURE_EXCLUDE", None, split_list),
    "output": ("POSTURE_OUTPUT", "output", lambda _var, value: value),
    "history": ("POSTURE_HISTORY", False, _env_bool),
    "thread": ("POSTURE_THREAD", 3, _env_positive_int),
    "mode": ("POSTURE_MODE", "append", _env_mode),
}


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="posturecollect", description=__doc__.split("\n\n", 1)[0]
    )
    parser.add_argument(
        "--version",
        action="version",
        version=posture.__version__,
        help="show the installed posture version and exit",
    )
    parser.add_argument(
        "--include",
        nargs="+",
        metavar=_SELECTION_METAVAR,
        default=None,
        help=(
            "only collect these source(s) or source.resource table(s), "
            "regardless of environment variables; the one way to reach a "
            "no-auth source (default: $POSTURE_INCLUDE)"
        ),
    )
    parser.add_argument(
        "--also",
        nargs="+",
        metavar=_SELECTION_METAVAR,
        default=None,
        help=(
            "collect these source(s) or source.resource table(s) as well as "
            "the default (or --include) set, regardless of environment "
            "variables (default: $POSTURE_ALSO)"
        ),
    )
    parser.add_argument(
        "--exclude",
        nargs="+",
        metavar=_SELECTION_METAVAR,
        default=None,
        help=(
            "skip these source(s) or source.resource table(s) "
            "(default: $POSTURE_EXCLUDE)"
        ),
    )
    parser.add_argument(
        "--output",
        default=None,
        metavar="PATH",
        help=(
            "directory to write parquet files into (default: $POSTURE_OUTPUT, "
            "else ./output)"
        ),
    )
    parser.add_argument(
        "--history",
        action=argparse.BooleanOptionalAction,
        default=None,
        help=(
            "write one dated file per table per day "
            "(<output>/<table>/<YYYY.MM.DD>.parquet) instead of "
            "overwriting a single <output>/<table>.parquet "
            "(default: $POSTURE_HISTORY, else off; --no-history overrides it)"
        ),
    )
    parser.add_argument(
        "--mode",
        choices=("append", "truncate"),
        default=None,
        metavar="MODE",
        help=(
            "write mode for all backends: "
            "'append' adds rows / uses date-partitioned object keys, "
            "'truncate' replaces rows / overwrites object keys; "
            "override per-backend with POSTURE_{S3,GCS,POSTGRES,BIGQUERY,SNOWFLAKE}_MODE "
            "(default: $POSTURE_MODE, else append)"
        ),
    )
    parser.add_argument(
        "--record-hosts",
        action="store_true",
        help=(
            "collect as normal, then print every host:port the run connected to, "
            "one per line, for egress allowlisting (a Snowflake network rule, a "
            "proxy); run it once somewhere with open egress"
        ),
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="verbose debug-level logging, including from posture's own collectors",
    )
    parser.add_argument(
        "--thread",
        type=int,
        default=None,
        metavar="N",
        help=(
            "number of sources to collect concurrently "
            "(default: $POSTURE_THREAD, else 3)"
        ),
    )
    parser.add_argument(
        "--env",
        type=Path,
        default=None,
        metavar="PATH",
        help=(
            "load environment variables from this file instead of the "
            "default .env (e.g. .env.nonprod)"
        ),
    )
    listing = parser.add_mutually_exclusive_group()
    listing.add_argument(
        "--catalog",
        action="store_true",
        help=(
            "list every source and its tables (narrowed by --include/--also/--exclude) "
            "and whether each source is configured, then exit"
        ),
    )
    listing.add_argument(
        "--variables",
        action="store_true",
        help=(
            "list the required and optional environment variables of every "
            "source (narrowed by --include/--also/--exclude) and whether each is set, "
            "then exit"
        ),
    )
    listing.add_argument(
        "--schema",
        default=None,
        metavar="SOURCE.RESOURCE",
        help="list the columns and types of this one table, then exit",
    )
    listing.add_argument(
        "--dry-run",
        action="store_true",
        help=(
            "list the source.table entries this run would collect, without "
            "collecting anything"
        ),
    )
    return parser.parse_args(argv)


def _use_env_file(path: Path) -> None:
    """Replace the variables posture auto-loaded from ``.env`` on import with
    those from ``path`` (see module docstring)."""
    if not path.is_file():
        raise SystemExit(f"--env file not found: {path}")
    for key in posture._DOTENV_KEYS:
        os.environ.pop(key, None)
    load_dotenv(path)


def _log_parameters(args: argparse.Namespace, argv: list[str] | None) -> None:
    """Log every resolved parameter, tagging each as explicitly passed or
    defaulted — helpful when debugging a run without re-reading the
    command line that kicked it off."""
    raw_argv = sys.argv[1:] if argv is None else argv
    for name, value in vars(args).items():
        flag = _ARG_FLAGS.get(name)
        env_var = _ENV_DEFAULTS[name][0] if name in _ENV_DEFAULTS else None
        # A BooleanOptionalAction flag's --no- form counts as explicit too.
        if flag and (flag in raw_argv or f"--no-{flag[2:]}" in raw_argv):
            origin = "explicit"
        elif env_var and os.environ.get(env_var):
            origin = f"environment {env_var}"
        else:
            origin = "default"
        logger.info("parameter %s = %r (%s)", name, value, origin)


def _apply_env_defaults(args: argparse.Namespace) -> None:
    """Fill each ``_ENV_DEFAULTS`` argument not passed on the command line
    from its environment variable, else its built-in default."""
    for name, (env_var, default, parse) in _ENV_DEFAULTS.items():
        if getattr(args, name) is None:
            value = os.environ.get(env_var)
            setattr(args, name, parse(env_var, value) if value else default)


def _output_path(output_dir: Path, table: str, *, history: bool) -> Path:
    if history:
        today = datetime.now(timezone.utc).date()
        return output_dir / table / f"{today:%Y.%m.%d}.parquet"
    return output_dir / f"{table}.parquet"


def _backend_mode(backend_key: str, default_mode: str) -> str:
    """Return the effective write mode for one backend.

    Checks ``POSTURE_{BACKEND}_MODE`` first; falls back to ``default_mode``
    (the global ``POSTURE_MODE`` / ``--mode`` value).
    """
    env_var = f"POSTURE_{backend_key.upper()}_MODE"
    raw = os.environ.get(env_var, "").strip().lower()
    if raw in ("append", "truncate"):
        return raw
    if raw:
        raise SystemExit(f"{env_var}={raw!r} is not valid; use 'append' or 'truncate'")
    return default_mode


def _active_object_backend_keys() -> list[str]:
    """Return object-storage backend keys whose required env vars are present."""
    from posture.storage import _backend_class  # type: ignore[attr-defined]

    active = []
    for key in _OBJECT_BACKENDS:
        cls = _backend_class(key)
        required = [
            f"{cls.env_prefix}_{k.upper()}" for k, req in cls.config_keys.items() if req
        ]
        if required and all(os.environ.get(v) for v in required):
            active.append(key)
    return active


def _active_backend_keys() -> list[str]:
    """Return backend keys whose required env vars are all present.

    Checks env vars only — no connections are opened. The actual backend
    is instantiated later, once per source thread, so a misconfigured
    backend fails per-source rather than aborting the whole run.
    """
    from posture.storage import _backend_class  # type: ignore[attr-defined]

    active = []
    for key in _TABLE_BACKENDS:
        cls = _backend_class(key)
        required = [
            f"{cls.env_prefix}_{k.upper()}" for k, req in cls.config_keys.items() if req
        ]
        if required:
            if all(os.environ.get(v) for v in required):
                active.append(key)
        else:
            # No individually-required keys (e.g. postgres): activate when
            # any key is present so the backend can validate the combination.
            any_vars = [f"{cls.env_prefix}_{k.upper()}" for k in cls.config_keys]
            if any(os.environ.get(v) for v in any_vars):
                active.append(key)
    return active


def _object_key(stem: str, prefix: str, *, mode: str) -> str:
    """Return the object key for an upload.

    ``mode="append"``: Hive-partitioned layout so Athena/Glue/Spark discover
    partitions automatically::

        [prefix/]<stem>/year=YYYY/month=MM/day=DD/<stem>.parquet

    ``mode="truncate"``: flat key, overwritten each run::

        [prefix/]<stem>.parquet
    """
    if mode == "append":
        from datetime import date

        today = date.today()
        rel = (
            f"{stem}/year={today.year:04d}"
            f"/month={today.month:02d}"
            f"/day={today.day:02d}"
            f"/{stem}.parquet"
        )
    else:
        rel = f"{stem}.parquet"
    return f"{prefix}/{rel}" if prefix else rel


def _s3_upload(
    local_path: Path,
    output_dir: Path,
    bucket: str,
    prefix: str,
    stem: str,
    *,
    mode: str,
) -> None:
    """Upload a completed local parquet file to S3."""
    try:
        import boto3
    except ImportError as exc:
        raise StorageConfigError(
            "boto3 is required for S3 upload; install with `pip install posture[s3]`",
            source="posture_s3",
        ) from exc
    key = _object_key(stem, prefix, mode=mode)
    expected_owner = os.environ.get("POSTURE_S3_EXPECTED_BUCKET_OWNER", "")
    try:
        client = boto3.client("s3")
        extra: dict[str, str] = {}
        if expected_owner:
            extra["ExpectedBucketOwner"] = expected_owner
        with local_path.open("rb") as fh:
            client.put_object(Bucket=bucket, Key=key, Body=fh, **extra)
    except Exception as exc:
        raise StorageWriteError(
            f"S3 upload failed for '{key}': {exc}", source="posture_s3"
        ) from exc
    logger.info("s3: uploaded s3://%s/%s", bucket, key)


def _gcs_upload(
    local_path: Path,
    bucket: str,
    prefix: str,
    stem: str,
    *,
    mode: str,
) -> None:
    """Upload a completed local parquet file to GCS."""
    try:
        from google.cloud import storage as gcs
    except ImportError as exc:
        raise StorageConfigError(
            "google-cloud-storage is required for GCS upload; "
            "install with `pip install posture[gcs]`",
            source="posture_gcs",
        ) from exc
    blob_name = _object_key(stem, prefix, mode=mode)
    try:
        client = gcs.Client()
        bkt = client.bucket(bucket)
        blob = bkt.blob(blob_name)
        with local_path.open("rb") as fh:
            blob.upload_from_file(fh, content_type="application/octet-stream")
    except Exception as exc:
        raise StorageWriteError(
            f"GCS upload failed for '{blob_name}': {exc}", source="posture_gcs"
        ) from exc
    logger.info("gcs: uploaded gs://%s/%s", bucket, blob_name)


class _UnavailableBackend:
    """Stands in for a table backend that could not be opened, so every table
    it should have received is reported as failed instead of "ok"."""

    def __init__(self, error: PostureError) -> None:
        self._error = error

    def write_page(self, *_args: Any, **_kwargs: Any) -> None:
        raise StorageConfigError(str(self._error)) from self._error


def _upload_to_table(
    path: Path,
    stem: str,
    column_types: dict[str, str],
    backend_key: str,
    backend: Any,
    *,
    mode: str,
) -> None:
    """Write one completed parquet file to one table backend, logging the
    outcome of a successful upload."""
    records = 0
    # Row groups keep memory bounded to one batch at a time.
    for batch in pq.ParquetFile(path).iter_batches():
        page = batch.to_pandas()
        # schema=column_types ensures the backend uses the manifest's declared
        # SQL types (str/int/float/bool/datetime/json) rather than inferring
        # them from the DataFrame's dtypes, which can differ from declared
        # types when a column was all-null.
        backend.write_page(page, stem, mode=mode, schema=column_types)
        records += len(page)
    logger.info(
        "%s: uploaded %d record(s) to table %s (mode=%s)",
        backend_key,
        records,
        stem,
        mode,
    )


def _push_to_backends(
    path: Path,
    output_dir: Path,
    stem: str,
    column_types: dict[str, str],
    table_backends: list[tuple[str, Any]],
    object_backends: dict[str, tuple[str, str]],
    *,
    mode: str,
) -> None:
    """Push a completed local parquet file to every active backend.

    Called only after the local file is fully written and renamed into place,
    so a backend never sees partial data: either the whole collection succeeded
    and backends receive the full dataset, or the local write failed and this
    function is never reached.

    A backend that fails does not stop the others. Every failure is logged,
    and one ``StorageWriteError`` naming them all is raised at the end.
    """
    failures: list[tuple[str, PostureError]] = []
    for backend_key, backend in table_backends:
        try:
            _upload_to_table(
                path,
                stem,
                column_types,
                backend_key,
                backend,
                mode=_backend_mode(backend_key, mode),
            )
        except PostureError as exc:
            _log_failure("%s: upload to table %s failed", backend_key, stem)
            failures.append((backend_key, exc))

    for backend_key, (bucket, prefix) in object_backends.items():
        effective_mode = _backend_mode(backend_key, mode)
        try:
            if backend_key == "s3":
                _s3_upload(path, output_dir, bucket, prefix, stem, mode=effective_mode)
            elif backend_key == "gcs":
                _gcs_upload(
                    local_path=path,
                    bucket=bucket,
                    prefix=prefix,
                    stem=stem,
                    mode=effective_mode,
                )
        except PostureError as exc:
            _log_failure("%s: upload of %s failed", backend_key, stem)
            failures.append((backend_key, exc))

    if failures:
        raise StorageWriteError(
            "; ".join(f"{key}: {exc}" for key, exc in failures)
        ) from failures[0][1]


def _log_failure(message: str, *args: object) -> None:
    """Log the exception being handled as one line, without a traceback, so a
    failed table doesn't look like a crash. ``--debug`` adds the traceback."""
    exc = sys.exc_info()[1]
    logger.error(
        f"{message}: %s", *args, exc, exc_info=logger.isEnabledFor(logging.DEBUG)
    )


def _collect_resource(
    ccm: Any,
    resource: str,
    stem: str,
    path: Path,
    output_dir: Path,
    table_backends: list[tuple[str, Any]],
    object_backends: dict[str, tuple[str, str]],
    *,
    mode: str,
) -> int:
    """Stream ``resource`` page-by-page into a local parquet file at ``path``.

    Once the local file is complete, pushes it to any active table backends
    and object-storage backends. Backends never see partial data: they are
    only written after the local file has been fully written and renamed into
    place, so a mid-run failure leaves them untouched.

    Writes locally to a ``.tmp`` sibling and only renames into place once
    every page has been written without error.
    """
    column_types = ccm.column_types(resource)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    writer: pq.ParquetWriter | None = None
    record_count = 0
    try:
        for page in ccm.collect_page(resource):
            if writer is None:
                writer = pq.ParquetWriter(tmp_path, arrow_schema(page, column_types))
            table = pa.Table.from_pandas(
                page, schema=writer.schema, preserve_index=False
            )
            writer.write_table(table)
            record_count += len(page)
    finally:
        if writer is not None:
            writer.close()
    if writer is not None:
        tmp_path.replace(path)
        _push_to_backends(
            path,
            output_dir,
            stem,
            column_types,
            table_backends,
            object_backends,
            mode=mode,
        )
    elif table_backends or object_backends:
        logger.info("%s: no records collected, nothing sent to backends", stem)
    return record_count


def _collect_source(
    source: str,
    resources: list[str],
    output_dir: Path,
    backend_keys: list[str],
    object_backends: dict[str, tuple[str, str]],
    *,
    history: bool,
    mode: str,
) -> list[dict[str, Any]]:
    """Collect ``resources`` of one source, returning one result dict per
    table (``table``, ``records``, ``seconds`` — wall-clock time spent on that
    table, failed or not — and ``status``, "ok" or "failed: <reason>").

    Called from its own thread when ``--thread`` > 1 — each source gets its
    own ``CCM`` instance, its own storage backend instances, and writes only
    to its own files, so sources share no mutable state and can run
    concurrently.
    """
    try:
        ccm = CCM(source)
    except (PostureError, ValueError) as exc:
        _log_failure("%s: skipped", source)
        return [
            {"table": source, "records": 0, "seconds": 0.0, "status": f"failed: {exc}"}
        ]

    # Instantiate table backends fresh per source so _truncated_tables state
    # is isolated to this thread.
    from posture.storage import open_storage

    # List of (key, instance) so per-backend mode can be resolved later.
    table_backends: list[tuple[str, Any]] = []
    for key in backend_keys:
        try:
            table_backends.append((key, open_storage(key)))
        except PostureError as exc:
            _log_failure("%s: cannot use %s backend", source, key)
            table_backends.append((key, _UnavailableBackend(exc)))

    results: list[dict[str, Any]] = []
    for resource in resources:
        stem = f"{source}_{resource}"
        path = _output_path(output_dir, stem, history=history)
        logger.info("%s.%s: collecting", source, resource)
        started = time.monotonic()
        try:
            record_count = _collect_resource(
                ccm,
                resource,
                stem,
                path,
                output_dir,
                table_backends,
                object_backends,
                mode=mode,
            )
        except PostureError as exc:
            seconds = time.monotonic() - started
            _log_failure("%s.%s: failed after %.1fs", source, resource, seconds)
            results.append(
                {
                    "table": stem,
                    "records": 0,
                    "seconds": seconds,
                    "status": f"failed: {exc}",
                }
            )
            continue
        seconds = time.monotonic() - started
        logger.info(
            "%s.%s: %d record(s) written to %s in %.1fs",
            source,
            resource,
            record_count,
            path,
            seconds,
        )
        results.append(
            {"table": stem, "records": record_count, "seconds": seconds, "status": "ok"}
        )
    return results


def _log_summary(results: list[dict[str, Any]]) -> None:
    """Log a summary table of every table collected this run, in the same
    order sources were submitted, so a run's end state is visible without
    scrolling back through the per-page log lines above it."""
    if not results:
        return
    table_width = max(len(r["table"]) for r in results)
    status_width = max(len(r["status"]) for r in results)
    header = (
        f"{'Table':<{table_width}}  {'Records':>10}  {'Seconds':>9}  "
        f"{'Status':<{status_width}}"
    )
    logger.info("Summary:")
    logger.info(header)
    logger.info("-" * len(header))
    for r in results:
        logger.info(
            f"{r['table']:<{table_width}}  {r['records']:>10}  {r['seconds']:>9.1f}  "
            f"{r['status']:<{status_width}}"
        )


def _use_portable_output() -> None:
    """Write stdout/stderr as UTF-8 with LF line endings whatever the
    platform defaults (see module docstring)."""
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8", newline="\n")


_OBJECT_ENV: dict[str, tuple[str, str]] = {
    "s3": ("POSTURE_S3_BUCKET", "POSTURE_S3_PREFIX"),
    "gcs": ("POSTURE_GCS_BUCKET", "POSTURE_GCS_PREFIX"),
}


def _resolve_backends() -> tuple[list[str], dict[str, tuple[str, str]]]:
    """Return active table backend keys and object backend config."""
    backend_keys = _active_backend_keys()
    object_backends: dict[str, tuple[str, str]] = {}
    for key in _active_object_backend_keys():
        bucket_var, prefix_var = _OBJECT_ENV[key]
        bucket = os.environ.get(bucket_var, "")
        prefix = os.environ.get(prefix_var, "").rstrip("/")
        if bucket:
            object_backends[key] = (bucket, prefix)
    return backend_keys, object_backends


def _log_active_backends(
    backend_keys: list[str],
    object_backends: dict[str, tuple[str, str]],
    mode: str,
) -> None:
    if backend_keys:
        logger.info(
            "Database backends active: %s",
            ", ".join(
                f"{key} (mode={_backend_mode(key, mode)})" for key in backend_keys
            ),
        )
    else:
        logger.info(
            "Database backends active: none (no POSTURE_POSTGRES_*, "
            "POSTURE_BIGQUERY_* or POSTURE_SNOWFLAKE_* connection variables set)"
        )
    for key, (bucket, prefix) in object_backends.items():
        effective = _backend_mode(key, mode)
        scheme = "gs" if key == "gcs" else "s3"
        dest = f"{scheme}://{bucket}/{prefix}" if prefix else f"{scheme}://{bucket}"
        logger.info("%s upload active: %s (mode=%s)", key.upper(), dest, effective)


def main(argv: list[str] | None = None) -> int:
    # Before parsing: --help/--version print from inside the parser.
    _use_portable_output()
    args = _parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.debug else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        force=True,
    )
    if args.env is not None:
        _use_env_file(args.env)
    _apply_env_defaults(args)

    if args.schema is not None:
        print(*schema_lines(args.schema), sep="\n")
        return 0
    if args.catalog or args.variables:
        tables = select_tables(args.include, args.exclude, args.also, every_source=True)
        lines = catalog_lines(tables) if args.catalog else variables_lines(tables)
        print(*lines, sep="\n")
        return 0

    _log_parameters(args, argv)
    output_dir = Path(args.output)
    sources = select_tables(args.include, args.exclude, args.also)

    if not sources:
        logger.warning(
            "No sources to collect: set the required environment "
            "variable(s) for a source, or check --include/--also/--exclude"
        )
        return 0

    if args.dry_run:
        print(*dry_run_lines(sources), sep="\n")
        return 0

    backend_keys, object_backends = _resolve_backends()

    logger.info(
        "Collecting %d source(s) with --thread %d: %s",
        len(sources),
        args.thread,
        ", ".join(sorted(sources)),
    )
    _log_active_backends(backend_keys, object_backends, args.mode)

    return _run_collection(args, output_dir, sources, backend_keys, object_backends)


def _run_collection(
    args: argparse.Namespace,
    output_dir: Path,
    sources: dict[str, list[str]],
    backend_keys: list[str],
    object_backends: dict[str, tuple[str, str]],
) -> int:
    all_results: list[dict[str, Any]] = []
    recorder = HostRecorder(enabled=args.record_hosts)
    with recorder, ThreadPoolExecutor(max_workers=args.thread) as pool:
        futures = {
            pool.submit(
                _collect_source,
                source,
                resources,
                output_dir,
                backend_keys,
                object_backends,
                history=args.history,
                mode=args.mode,
            ): source
            for source, resources in sources.items()
        }
        for future, source in futures.items():
            try:
                all_results.extend(future.result())
            except Exception as exc:  # noqa: BLE001 - one source must not stop the rest
                _log_failure("%s: unhandled error", source)
                all_results.append(
                    {
                        "table": source,
                        "records": 0,
                        "seconds": 0.0,
                        "status": f"failed: {exc}",
                    }
                )

    _log_summary(all_results)
    if recorder.hosts:
        print(*recorder.hosts, sep="\n")
    had_failure = any(r["status"] != "ok" for r in all_results)
    return 1 if had_failure else 0


if __name__ == "__main__":
    raise SystemExit(main())
