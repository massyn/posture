# Storage

For developers writing collected DataFrames to files, databases or cloud storage.

Writing a DataFrame somewhere durable.

```python
from posture import write_storage

write_storage(df, "csv", "hosts", config={"path": "output"})                 # output/<tenancy>/hosts.csv
write_storage(df, "parquet", "hosts", config={"path": "output"})             # output/<tenancy>/hosts.parquet
write_storage(df, "sqlite", "hosts", config={"path": "output/posture.db"})   # table "hosts"
write_storage(df, "duckdb", "hosts", config={"path": "output/posture.duckdb"})  # table "hosts"
write_storage(df, "postgres", "hosts", config={"dsn": "postgresql://..."})   # table "hosts"
write_storage(                                                               # same, discrete keys
    df, "postgres", "hosts",
    config={"host": "...", "dbname": "...", "user": "...", "password": "..."},
)
write_storage(df, "gcs", "hosts", config={"bucket": "my-bucket"})            # gs://my-bucket/hosts/<tenancy>.parquet
write_storage(df, "s3", "hosts", config={"bucket": "my-bucket"})             # s3://my-bucket/hosts/<tenancy>.parquet
write_storage(df, "bigquery", "hosts", config={"project_id": "...", "dataset_id": "..."})  # table "hosts"
write_storage(                                                               # snowflake
    df, "snowflake", "hosts",
    config={
        "account": "...", "database": "...", "schema": "...",
        "authenticator": "SNOWFLAKE", "user": "...", "password": "...",
    },
)
```

`storage` is one of `"csv"`, `"json"`, `"parquet"`, `"sqlite"`, `"duckdb"`, `"postgres"`,
`"gcs"`, `"s3"`, `"bigquery"`, `"snowflake"`. Postgres accepts either a single `dsn` or
discrete `host`/`port`/`dbname`/`user`/`password` keys (same convention every collector
uses for its own credentials, resolved from `POSTURE_POSTGRES_HOST` etc. if not passed
explicitly). `dsn` takes precedence if both are given.

`gcs`, `s3`, `bigquery`, and `snowflake` each require an extra to install (`pip install
posture[gcs]` / `posture[s3]` / `posture[bigquery]` / `posture[snowflake]`; see
[Installation](installation.md)) and authenticate the way their respective SDK always does
(Application Default Credentials for `gcs`/`bigquery`; the standard boto3 credential
chain for `s3`). `snowflake` has no default `authenticator`, so every tenancy states its own
auth method (`"SNOWFLAKE"` for password, `"WORKLOAD_IDENTITY"` with a
`workload_identity_provider`, key-pair via `private_key_file`, etc.) explicitly via config
or `POSTURE_SNOWFLAKE_AUTHENTICATOR`; `role`/`warehouse` are optional with no
tenancy-specific default either. Omit them to use the connecting user's own account
defaults.

`gcs`/`s3` own an opinionated object-key layout rather than taking a `path` prefix:
`<name>/<tenancy>.parquet` for `truncate`, where `tenancy` comes from the `TENANCY` env var
(default `"default"`). For `append`:

- `gcs`: `<name>/<tenancy>/<YYYY-MM-DD>.parquet`
- `s3`: `<name>/<tenancy>/YEAR=<yyyy>/MONTH=<mm>/DAY=<dd>/<name>.parquet`, Hive-style
  partitioning so the output is directly queryable by Athena/Glue without a separate
  partition-projection config.

`mode` controls both overwrite behaviour and history. For the local file backends
(`csv`/`json`/`parquet`), every path is rooted `<path>/<tenancy>/<name>...` (tenancy
first, then table name, then date) from the `TENANCY` env var (default `"default"`), so
a query engine like DuckDB can glob/prune by tenancy without touching other tenancies'
files:

- `"truncate"` (the default, since the latest load is all posture cares about by default)
  overwrites/replaces in place: `output/default/hosts.csv`, or `output/default/hosts.parquet`.
- `"append"` keeps a dated snapshot per day: `output/default/hosts/2026/08/22/hosts.csv`.

For the database backends (`sqlite`/`duckdb`/`postgres`/`bigquery`/`snowflake`), every row also
carries a `tenancy` column (from the `TENANCY` env var), so a table can be shared by
several tenancies without one tenancy's write clobbering another's rows. `"truncate"` here
means tenancy-scoped, not table-scoped: it deletes only the current tenancy's existing
rows before inserting the fresh set, leaving other tenancies' rows in the same table
untouched. `"append"` inserts on top of whatever's already there. Either way, opt
into `"append"` deliberately, as it has real storage growth implications the default
doesn't.

The database backends also evolve the table's schema across runs rather than requiring
it to stay fixed: a column present in the DataFrame but not yet in the table is added
(`ALTER TABLE ADD COLUMN`, or BigQuery's own `ALLOW_FIELD_ADDITION` load option); a
column present in the table but missing from the current DataFrame is left untouched
(never dropped) and logged as a warning, since a disappearing column usually means an
upstream field went away rather than something this library should act on unasked.

Every file write goes through a temp file and an atomic rename, so a failure partway
through never leaves a broken file at the real path. For a paginated collection, use
`write_page()` on a backend instance instead of `write_storage()`. See
[Paginated retrieval](usage.md#paginated-retrieval-for-large-resources). Note that
`write_page()` is not atomic across pages: a failure partway through leaves the pages
written so far in place of the previous snapshot (see
[a failed paginated write](usage.md#a-failed-paginated-write-leaves-partial-data)).

## Pinning column types with `schema=`

By default the database backends infer each SQL column's type from the DataFrame's
dtypes. That reads the type off the *data*, so a column that is entirely null on one
run lands as text and gets its real type on the next, a schema change BigQuery and
Snowflake reject outright. Pass `schema=` (column name to posture type name) to declare
the types from the collector's manifest instead:

```python
ccm = CCM("azure_entra")

df = ccm.collect("users")
write_storage(
    df, "bigquery", "azure_entra_users",
    config={"project_id": "...", "dataset_id": "..."},
    mode="append",
    schema=ccm.column_types("users"),   # {'id': 'str', 'is_resource_account': 'bool', ...}
)
```

`Collector.column_types(resource)` returns that mapping: the manifest's declared types
plus the `_collected_at` timestamp `collect()` appends. `write()`, `write_page()` and
`write_storage()` all take `schema=` (as does parquet's `write_stream()`). It applies
to `sqlite`/`duckdb`/`postgres`/`bigquery`/`snowflake` and to the parquet-writing file
backends (`parquet`/`s3`/`gcs`); `csv`/`json` store no types and ignore it. Columns not named in
the mapping (a backend's own `tenancy`/`upload_timestamp`, anything you add yourself)
still fall back to dtype inference. Omitting `schema=` keeps the pure-inference
behaviour unchanged.
