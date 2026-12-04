"""Storage ABC: config resolution, path layout, and atomic file writes shared
by every local file-backed storage backend (csv/json/parquet).

One Storage instance = one target location (a base directory, or — for
sqlite — one database file), matching Collector's "one instance = one
tenancy" convention.

Two write methods, mirroring Collector.collect()/collect_page():

- ``write(df, name, mode=...)`` — one-shot: the whole DataFrame becomes a
  single file (or, in "append" mode, a dated snapshot file).
- ``write_page(df, name, mode=...)`` — call once per page when the caller is
  already iterating pages (e.g. off Collector.collect_page()) rather than
  holding a whole resource in memory. Each call writes its own
  uniquely-named file under a per-``name`` directory.

Path layout, driven by ``mode`` and the ``TENANCY`` env var (default
"default") — tenancy first, then table name, then date, so a DuckDB query
over ``<path>/<tenancy>/<name>/**/*.<ext>`` can prune on tenancy without
touching other tenancies' files:

- truncate, write():       <path>/<tenancy>/<name>.<ext>                              (overwritten every run)
- truncate, write_page():  <path>/<tenancy>/<name>/<uuid>.<ext>                        (directory cleared on the run's first page)
- append,   write():       <path>/<tenancy>/<name>/<YYYY>/<MM>/<DD>/<name>.<ext>       (one snapshot per day)
- append,   write_page():  <path>/<tenancy>/<name>/<YYYY>/<MM>/<DD>/<uuid>.<ext>       (that day's dir cleared on the run's first page)

Errors: a missing/invalid config value or `mode` raises StorageConfigError
(also a ValueError, for backward compatibility); anything that goes wrong
during the actual write — a driver/library exception from pandas, sqlite3,
duckdb, or psycopg — is wrapped as StorageWriteError with the original
exception attached as __cause__. Both are PostureError subclasses, so
`except PostureError` catches every storage failure the same way it catches
every collector failure.
"""

from __future__ import annotations

import os
import uuid
from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, ClassVar, Protocol, runtime_checkable

import pandas as pd

from posture.exceptions import StorageConfigError, StorageError, StorageWriteError

_MODES = ("truncate", "append")

#: A ``schema`` argument to ``write``/``write_page``: column name -> posture
#: type name (``str``/``int``/``float``/``bool``/``datetime``/``json``), as
#: returned by ``Collector.column_types``. ``None`` means "infer every column
#: type from the DataFrame's dtypes", the pre-schema behaviour.
Schema = Mapping[str, str]


def resolve_sql_type(
    col: str,
    series: pd.Series,
    schema: Schema | None,
    type_map: Mapping[str, str],
    infer: Callable[[pd.Series], str],
) -> str:
    """SQL type for ``col``: from the declared ``schema`` when it names the
    column, otherwise inferred from ``series``' dtype.

    ``type_map`` translates a posture type name to this backend's SQL type
    string. Columns a backend adds itself (``tenancy``, ``upload_timestamp``,
    ``_collected_at`` when absent from a hand-built schema) fall through to
    inference, which is reliable for them — they are never all-null. An
    unrecognised declared type name also falls through rather than raising.
    """
    if schema is not None:
        declared = schema.get(col)
        mapped = type_map.get(declared) if declared is not None else None
        if mapped is not None:
            return mapped
    return infer(series)


@runtime_checkable
class StorageBackend(Protocol):
    """The contract every storage backend (file-based or table-based) must
    satisfy — the actual type behind the "csv"/"json"/.../"postgres" keys in
    posture.storage's registry. Both Storage and TableStorage implement it
    structurally; a class satisfies it by having matching methods, no
    explicit subclassing required (that's what makes it a Protocol rather
    than another ABC to inherit from)."""

    def __init__(self, config: dict[str, Any] | None = None) -> None: ...

    def write(
        self,
        df: pd.DataFrame,
        name: str,
        *,
        mode: str = ...,
        schema: Schema | None = ...,
    ) -> None: ...

    def write_page(
        self,
        df: pd.DataFrame,
        name: str,
        *,
        mode: str = ...,
        schema: Schema | None = ...,
    ) -> None: ...


def _check_mode(mode: str, *, source: str) -> None:
    if mode not in _MODES:
        raise StorageConfigError(
            f"Invalid mode '{mode}': must be one of {_MODES}", source=source
        )


class _ConfigResolverMixin:
    """Explicit-kwarg-then-env-var config resolution, same rules as
    Collector._resolve_config (posture/base.py) — duplicated rather than
    shared across the two class hierarchies since Collector's version is
    entangled with URL normalisation that storage backends don't need."""

    #: Env var prefix used for config resolution, e.g. "POSTURE_CSV".
    env_prefix: str = ""

    #: key -> required. A required key missing everywhere raises
    #: StorageConfigError (also a ValueError).
    config_keys: ClassVar[dict[str, bool]] = {}

    def _resolve_config(self, explicit: dict[str, Any]) -> dict[str, Any]:
        resolved: dict[str, Any] = {}
        for key, required in self.config_keys.items():
            if key in explicit:
                resolved[key] = explicit[key]
                continue
            env_var = f"{self.env_prefix}_{key.upper()}"
            value = os.environ.get(env_var)
            if value is None:
                if required:
                    raise StorageConfigError(
                        f"Missing required config '{key}': set it explicitly or "
                        f"via env var {env_var}",
                        source=self.env_prefix.lower(),
                    )
                continue
            resolved[key] = value
        return resolved


class Storage(_ConfigResolverMixin, ABC):
    """Base class for a single local file-backed storage target."""

    config_keys: ClassVar[dict[str, bool]] = {"path": True}

    #: File extension written for this format, e.g. "csv".
    extension: str = ""

    def __init__(self, config: dict[str, Any] | None = None) -> None:
        self._config = self._resolve_config(config or {})
        self._base_dir = Path(self._config["path"])
        self._tenancy = os.environ.get("TENANCY", "default")
        # Captured once per instance (i.e. once per collection run) so every
        # row/page written through this instance carries the same value,
        # rather than the moment each individual file happens to be written.
        self._upload_timestamp = pd.Timestamp.now(tz=timezone.utc).tz_localize(None)
        # Tracks which (name) page directories have already been cleared this
        # run, so only the first page of a given name wipes prior contents —
        # later pages just add to it. Applies to both modes: truncate clears
        # the whole <name> dir, append clears just today's dated subdir.
        self._truncated_dirs: set[str] = set()

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(path={self._base_dir!s}, tenancy={self._tenancy!s})"

    def _add_upload_timestamp(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        df["upload_timestamp"] = self._upload_timestamp
        return df

    def write(
        self,
        df: pd.DataFrame,
        name: str,
        *,
        mode: str = "truncate",
        schema: Schema | None = None,
    ) -> None:
        """Write the whole of ``df`` as a single file.

        ``schema`` pins declared column types in formats that store them
        (parquet, and s3/gcs, which write parquet) — so the same column has
        the same type in every file of a multi-file dataset, rather than
        ``null`` in a file where it happened to be all-null. CSV/JSON store
        no types and ignore it.
        """
        _check_mode(mode, source=self.env_prefix.lower())
        df = self._add_upload_timestamp(df)
        path = self._path_for(name, mode=mode, paginated=False)
        self._atomic_write(df, path, schema)

    def write_page(
        self,
        df: pd.DataFrame,
        name: str,
        *,
        mode: str = "truncate",
        schema: Schema | None = None,
    ) -> None:
        """Write one page of ``name`` as its own uniquely-named file.

        Call once per page from a loop over Collector.collect_page() rather
        than materialising the whole resource first. The first page for a
        given ``name`` clears out any files already in its target directory
        before writing — the whole ``<name>`` directory in truncate mode, or
        just that day's ``<YYYY>/<MM>/<DD>`` directory in append mode — so
        re-running the same day doesn't accumulate duplicate uuid-named
        files; later pages in the same run just add to it. ``schema`` is
        applied per file exactly as in ``write()``.

        Not atomic across pages: if collection fails on a later page, the
        pages already written stay in place of the previous data, so treat
        the target as invalid until a later run completes.
        """
        _check_mode(mode, source=self.env_prefix.lower())
        df = self._add_upload_timestamp(df)
        if name not in self._truncated_dirs:
            self._clear_dir(self._page_dir(name, mode=mode))
            self._truncated_dirs.add(name)
        path = self._path_for(name, mode=mode, paginated=True)
        self._atomic_write(df, path, schema)

    def _tenancy_name_dir(self, name: str) -> Path:
        return self._base_dir / self._tenancy / name

    def _dated_dir(self, name: str) -> Path:
        today = datetime.now(timezone.utc).date()
        return (
            self._tenancy_name_dir(name) / f"{today:%Y}" / f"{today:%m}" / f"{today:%d}"
        )

    def _page_dir(self, name: str, *, mode: str) -> Path:
        return (
            self._dated_dir(name) if mode == "append" else self._tenancy_name_dir(name)
        )

    def _path_for(self, name: str, *, mode: str, paginated: bool) -> Path:
        if not paginated:
            if mode == "append":
                return self._dated_dir(name) / f"{name}.{self.extension}"
            return self._base_dir / self._tenancy / f"{name}.{self.extension}"
        return self._page_dir(name, mode=mode) / f"{uuid.uuid4().hex}.{self.extension}"

    @staticmethod
    def _clear_dir(path: Path) -> None:
        if not path.is_dir():
            return
        for child in path.iterdir():
            if child.is_file():
                child.unlink()

    def _atomic_write(
        self, df: pd.DataFrame, path: Path, schema: Schema | None
    ) -> None:
        """Write to a ``.tmp`` sibling first, then rename into place — a
        failure partway through ``_dump`` never leaves a broken/truncated
        file at ``path``, only an orphaned ``.tmp``. Any failure here — from
        pandas/pyarrow or the filesystem — becomes StorageWriteError with
        the original exception as __cause__."""
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp_path = path.with_suffix(path.suffix + ".tmp")
            self._dump(df, tmp_path, schema)
            tmp_path.replace(path)
        except StorageError:
            raise
        except Exception as exc:
            raise StorageWriteError(
                f"Failed to write '{path}': {exc}", source=self.env_prefix.lower()
            ) from exc

    @abstractmethod
    def _dump(self, df: pd.DataFrame, path: Path, schema: Schema | None) -> None:
        """Write ``df`` to ``path`` in this backend's format, applying
        ``schema``'s declared column types where the format stores types."""


class TableStorage(_ConfigResolverMixin, ABC):
    """Base class shared by one-database/one-table-per-name backends
    (sqlite/duckdb/postgres/bigquery). A table isn't a file, so these don't
    use Storage's directory/pagination path layout — but they share the
    exact same truncate-on-first-page tracking Storage.write_page() uses.

    Every table written through this base carries a "tenancy" column (from
    the TENANCY env var, default "default") — so a table can be shared by
    several tenancies without one tenancy's write clobbering another's rows.
    Because of that, "truncate" here means tenancy-scoped, not table-scoped:
    subclasses implement ``_write_table(df, name, recreate=...)`` such that
    ``recreate=True`` deletes only the current tenancy's existing rows before
    inserting the fresh set (table structure/other tenancies' rows untouched);
    ``recreate=False`` just inserts on top of whatever's already there. Use
    ``self._tenancy`` and ``self._add_tenancy_column(df)`` from subclasses
    rather than reading the env var directly, so the convention stays in one
    place.
    """

    def __init__(self, config: dict[str, Any] | None = None) -> None:
        self._config = self._resolve_config(config or {})
        self._tenancy = os.environ.get("TENANCY", "default")
        # Captured once per instance (i.e. once per collection run) so every
        # row written through this instance carries the same value, rather
        # than the moment each individual table load happens to run.
        self._upload_timestamp = pd.Timestamp.now(tz=timezone.utc).tz_localize(None)
        # Tracks which tables this run has already recreated, so only the
        # first page of a truncating write_page() clears prior rows.
        self._truncated_tables: set[str] = set()

    def _add_tenancy_column(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        df["tenancy"] = self._tenancy
        return df

    def _add_upload_timestamp(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        df["upload_timestamp"] = self._upload_timestamp
        return df

    def write(
        self,
        df: pd.DataFrame,
        name: str,
        *,
        mode: str = "truncate",
        schema: Schema | None = None,
    ) -> None:
        _check_mode(mode, source=self.env_prefix.lower())
        df = self._add_upload_timestamp(df)
        self._call_write_table(df, name, recreate=mode == "truncate", schema=schema)

    def write_page(
        self,
        df: pd.DataFrame,
        name: str,
        *,
        mode: str = "truncate",
        schema: Schema | None = None,
    ) -> None:
        """Append one page of ``name`` to its table.

        In ``truncate`` mode the first page for a given ``name`` recreates
        the table. Not atomic across pages: if collection fails on a later
        page, the pages already written stay in place of the previous data,
        so treat the table as invalid until a later run completes.
        """
        _check_mode(mode, source=self.env_prefix.lower())
        df = self._add_upload_timestamp(df)
        if mode == "truncate" and name not in self._truncated_tables:
            self._call_write_table(df, name, recreate=True, schema=schema)
            self._truncated_tables.add(name)
            return
        self._call_write_table(df, name, recreate=False, schema=schema)

    def _call_write_table(
        self,
        df: pd.DataFrame,
        name: str,
        *,
        recreate: bool,
        schema: Schema | None,
    ) -> None:
        """Wraps _write_table() so any driver exception (psycopg, sqlite3,
        duckdb, ...) becomes StorageWriteError with the original as
        __cause__, instead of a different raw exception type per backend."""
        try:
            self._write_table(df, name, recreate=recreate, schema=schema)
        except StorageError:
            raise
        except Exception as exc:
            raise StorageWriteError(
                f"Failed to write table '{name}': {exc}",
                source=self.env_prefix.lower(),
            ) from exc

    @abstractmethod
    def _write_table(
        self,
        df: pd.DataFrame,
        name: str,
        *,
        recreate: bool,
        schema: Schema | None,
    ) -> None:
        """Write ``df`` into table ``name``, recreating it first if ``recreate``.

        ``schema`` (column name -> posture type name) pins SQL column types
        for the columns it names; any column absent from it — including the
        backend-added ``tenancy``/``upload_timestamp`` — has its type
        inferred from the DataFrame's dtypes, as before. ``None`` infers
        every column.
        """
