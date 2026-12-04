# API reference

For developers calling posture from Python. Everything here is exported from the top-level `posture` package.

## CCM

`CCM(source, config=None, *, record_limit=None)` returns a collector for `source`. One instance is one snapshot. It raises `SourceUnknown` if no collector is registered under that name.

| Argument | Meaning |
|----------|---------|
| `source` | The source name, for example `"crowdstrike"`. See the [collector pages](../collectors/index.md). |
| `config` | A dict of credential and option overrides. Anything missing is read from the source's environment variables. |
| `record_limit` | Caps the raw records fetched per resource. For a quick smoke test, not a full run. |

Constructing a collector also runs the [update check](../guide/usage.md#update-check).

## Collector methods

| Method | Returns | Description |
|--------|---------|-------------|
| `collect(resource)` | `pandas.DataFrame` | The complete table for `resource`, or an exception. Wraps `collect_page()` and joins every page. |
| `collect_page(resource)` | iterator of `DataFrame` | One DataFrame per API page, for resources too large to hold in memory. See [paginated retrieval](../guide/usage.md#paginated-retrieval-for-large-resources). |
| `tables()` | `list[str]` | The resource names this collector declares. |
| `schema(resource)` | `dict` | A copy of the manifest entry for `resource`. Changing it does not affect the collector. |
| `column_types(resource)` | `dict[str, str]` | Column name to type (`str`, `int`, `float`, `bool`, `datetime` or `json`), plus `_collected_at`. Pass it to a storage backend as `schema=`. |
| `report(resource)` | `dict` | Pages, records, retries, rate-limit count, coercion warnings, duration and collection time for a resource already collected. Raises `ResourceUnknown` before then. |
| `flush_cache()` | `None` | Clears every cached table. This is the only cache invalidation. |

An unknown `resource` raises `ResourceUnknown` from every method that takes one.

## Discovery functions

| Function | Returns |
|----------|---------|
| `catalog(filter=None)` | Every source with its required config and resources. `filter="environment"` keeps sources whose variables are all set, `filter="runnable"` also keeps no-auth sources. |
| `runnable_sources()` | Shorthand for `catalog(filter="runnable")`. |
| `storage_catalog()` | Every storage backend with its required and optional config. |

See [Discovering sources](../guide/discovery.md).

## Storage functions

| Function | Description |
|----------|-------------|
| `write_storage(df, storage, name, config=None, *, mode="truncate", schema=None)` | Write one DataFrame to a backend. |
| `open_storage(storage, config=None)` | Return a backend instance to reuse across writes, or to call `write_page()` on. |

See [Storage](../guide/storage.md).

## Other

| Name | Description |
|------|-------------|
| `check_for_update()` | Returns the newer version string from PyPI, or `None`. |
| Exceptions | See [Errors](errors.md). |
