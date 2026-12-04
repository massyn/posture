# Usage

For developers calling posture from Python. You need `posture` installed and credentials for one source.

```python
from posture import CCM

ccm = CCM("crowdstrike")                          # creds from CROWDSTRIKE_* env vars
ccm = CCM("crowdstrike", {"client_id": "xxx"})    # partial override, rest from env

df = ccm.collect("hosts")                          # always a complete pandas DataFrame
ccm.flush_cache()                                  # the only cache invalidation
```

`collect()` always returns a complete `pandas.DataFrame` for the requested resource, or
raises. There is no such thing as a partial snapshot in this library.

## Paginated retrieval, for large resources

For a resource too large to comfortably hold in memory as one DataFrame (e.g. MDE's
`machine_vulnerabilities`), use `collect_page()` instead. It yields one DataFrame per
underlying API page, so peak memory is bounded to a single page rather than the whole
resource:

```python
from posture import open_storage

store = open_storage("sqlite", {"path": "posture.db"})
for df in ccm.collect_page("machine_vulnerabilities"):
    store.write_page(df, "machine_vulnerabilities", mode="append")
```

`open_storage("sqlite", ...)` mirrors `CCM("crowdstrike", ...)`: one instance, reused across
writes. A concrete class (`from posture.storage import SqliteStorage`) works identically
when the backend is hardcoded rather than a runtime value.

`collect()` is a thin wrapper over `collect_page()` that concatenates every page
into one DataFrame, so both share the same all-or-nothing guarantee: if collection
fails partway through, an exception propagates and no partial data is left for the
caller to mistake for a complete snapshot.

`write_page()` writes each page as its own file. For parquet specifically, use
`write_stream()` instead to append every page as a row group of one single output
file rather than one file per page:

```python
from posture import open_storage

store = open_storage("parquet", {"path": "output"})
with store.write_stream(
    "machine_vulnerabilities", schema=ccm.column_types("machine_vulnerabilities")
) as stream:
    for df in ccm.collect_page("machine_vulnerabilities"):
        stream.write(df)
```

Pass `schema=` so each column gets the type declared in the manifest. Without it, the
file's schema is inferred from the first page, so a column that's empty on page one is
typed `null` and the first later page with a value in it fails to write.

The file is only finalised (renamed into place) when the `with` block exits without
an exception. This is the same atomic-write guarantee as every other backend. `write_stream()`
is parquet-only; every other backend keeps `write_page()`'s one-file-per-page
behaviour.

### A failed paginated write leaves partial data

Writing page by page trades atomic replacement for bounded memory. `write_storage()`
only writes once `collect()` has returned a complete frame, so a failed collection
leaves the previous snapshot untouched. With `write_page()` the first page replaces the
previous data straight away (the target directory, or the table, in `truncate` mode),
so if collection fails on a later page, `collect_page()` raises out of your loop but the
pages already written stay in storage. Treat that storage as invalid until a later run
completes. `write_stream()` on the parquet backend does not have this problem, because it
renames the single file into place only once every page has been written.

## Update check

Constructing a collector with `CCM(...)` checks PyPI once per process and logs a
warning (on the `posture` logger) if a newer release is available. It is best-effort:
any network failure is swallowed silently and never delays a run by more than two
seconds. Set `POSTURE_VERSION_CHECK=0` to disable it, or call it yourself:

```python
from posture import check_for_update

check_for_update()  # returns the newer version string, or None
```
