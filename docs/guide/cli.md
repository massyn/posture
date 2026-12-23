# Command line: posturecollect

For anyone who wants to extract data without writing code. You need `posture` installed and credentials set for at least one source.

`pip install posture` also installs a `posturecollect` console command, a
zero-code way to extract every table from every collector straight to
Parquet. No script to write, no storage backend to wire up: point it at an
output directory and it walks every registered collector, streaming each
resource page-by-page into its own parquet file.

```bash
posturecollect
```

With no flags, it scans the environment for every source that has all of
its required variables set (the same check `catalog(filter="environment")`
does) and collects all of them in one pass. It's the fastest way to pull a
full, current snapshot of everything you have credentials for into local
Parquet files, e.g. for ad hoc analysis in DuckDB/pandas or a one-off load
into a warehouse.

```bash
posturecollect --include crowdstrike endoflife   # only these sources, regardless of environment
posturecollect --include crowdstrike.hosts       # only this one table (<source>.<resource>)
posturecollect --also endoflife macadmins        # everything configured, plus these sources/tables
posturecollect --exclude qualys snyk.issues      # everything configured, minus these sources/tables
posturecollect --output ./data                   # base directory for the parquet files (default: $POSTURE_OUTPUT, else ./output)
posturecollect --output ./data --history         # one dated file per table per day, instead of overwriting
posturecollect --no-history                      # overwrite, even if POSTURE_HISTORY=true
posturecollect --thread 5                        # collect this many sources concurrently (default: $POSTURE_THREAD, else 3)
posturecollect --debug                           # verbose logging, with full tracebacks for failures
posturecollect --env .env.nonprod                # read settings from this file instead of .env
posturecollect --record-hosts                    # collect as normal, then print every host:port the run connected to
```

To see what is there before collecting anything:

```bash
posturecollect --catalog                         # every source and its tables, and whether each source is configured
posturecollect --catalog --include qualys        # just these sources/tables (--also/--exclude work too)
posturecollect --variables --include qualys      # required and optional env vars per source, and whether each is set
posturecollect --schema crowdstrike.hosts        # the columns and types of one table
posturecollect --dry-run                         # the source.table entries this run would collect, without collecting
posturecollect --version                         # the installed posture version
```

`--catalog` and `--variables` cover every registered source, configured or
not, narrowed by `--include`/`--also`/`--exclude`. `--variables` shows whether each
variable is set, never its value. `--dry-run` resolves the selection exactly
as a real run would (environment, `--env`, `--include`, `--also`, `--exclude`) and
prints one `source.table` per line. All four exit without sending a request;
only one can be used at a time.

A no-auth source (e.g. `endoflife`, `macadmins`) has nothing to check, so
the default environment-variable scan never picks it up; name it to collect
it. `--include` collects only what it names, while `--also` adds its entries
to the default scan (or to `--include`), so one run can collect everything
you have credentials for plus the free feeds:

```bash
posturecollect --also endoflife macadmins
```

`--include`, `--also` and `--exclude` all take `<source>` (every resource of
it) or `<source>.<resource>` (only that table) entries. The starting set is
`--include` (or the default environment scan if there's no `--include`),
`--also` is added to it, `--exclude` is applied last, and a source left with
no tables is skipped. An entry naming an unknown source or resource stops the
run with an error. Each can also be set as `POSTURE_INCLUDE` /
`POSTURE_ALSO` / `POSTURE_EXCLUDE` in your shell or `.env` (comma- or
space-separated, e.g. `POSTURE_EXCLUDE=qualys,snyk.issues`); the flag wins
if both are given.

`--env PATH` uses that file in place of the default `.env`, not on top of
it: every variable the default `.env` set is cleared first, so a source
configured only in `.env` isn't collected during a `.env.nonprod` run.
Variables exported in your shell still take precedence over either file.

`--output` can also be set as `POSTURE_OUTPUT` in your shell or `.env`. The order is:
`--output` if given, then `POSTURE_OUTPUT`, then `./output`. Because it's read after
`--env` has swapped files, `.env` and `.env.nonprod` can each name their own output
directory, so prod and nonprod runs don't overwrite each other's files.

`--history` works the same way through `POSTURE_HISTORY` (`true`/`false`, also
`yes`/`no`, `on`/`off`, `1`/`0`). Pass `--no-history` to turn it off for one run when
the env file has it on. Any other value stops the run with an error rather than
guessing.

`--thread` can likewise be set as `POSTURE_THREAD` (a positive integer); the flag
wins if both are given, and anything that isn't a positive integer stops the run.

Every resource is streamed page-by-page straight into its parquet file, so
memory use stays bounded to a single page regardless of table size. A
resource with millions of rows collects the same way as one with ten.
Output is one file per `<source>_<resource>`:

- default: `<output>/<source>_<resource>.parquet` (overwritten every run, so
  point a DuckDB/pandas read at the directory for the latest snapshot)
- `--history`: `<output>/<source>_<resource>/<YYYY.MM.DD>.parquet` (one
  dated snapshot per day, so scheduling it as a daily cron job builds up a
  queryable history for free)

A failure on one source or resource is logged and doesn't stop the rest of
the run. Everything else still gets collected. `posturecollect` exits
non-zero if anything failed, and prints a summary table (table name, record
count, seconds taken, status) once every source has finished, so a run's outcome is
visible at a glance without scrolling back through the log.

## Write to additional storage backends

`posturecollect` always writes local Parquet files. Additional backends
activate automatically when their required environment variables are present.
No flags or code changes are needed: set the variables and they appear. Any
number of backends can be active at once.

The local Parquet file acts as a checkpoint for every backend. A backend only
receives data after the local file is fully written and renamed into place —
so a mid-run failure leaves the backend untouched, with its previous data
intact rather than a partial replacement.

Every upload is logged, for example
`postgres: uploaded 490 record(s) to table endoflife_products (mode=append)`.
If a backend fails or is misconfigured, the other backends still receive the
data, the table shows as failed in the summary, and `posturecollect` exits with
a non-zero code. A variable set to an empty value counts as not set.

### Database backends (Postgres, BigQuery, Snowflake)

Set the backend's variables and it activates:

| Backend | Required variables |
|---|---|
| Postgres | `POSTURE_POSTGRES_DSN`, or `POSTURE_POSTGRES_HOST` + `POSTURE_POSTGRES_DBNAME` + `POSTURE_POSTGRES_USER` + `POSTURE_POSTGRES_PASSWORD` |
| BigQuery | `POSTURE_BIGQUERY_PROJECT_ID` + `POSTURE_BIGQUERY_DATASET_ID` |
| Snowflake | `POSTURE_SNOWFLAKE_ACCOUNT` + `POSTURE_SNOWFLAKE_DATABASE` + `POSTURE_SNOWFLAKE_SCHEMA` + `POSTURE_SNOWFLAKE_AUTHENTICATOR` |

The `--mode` flag (or `POSTURE_MODE`) controls how database backends write:

- `append` (default): insert rows alongside existing ones. Each run adds the
  latest data without touching previous rows.
- `truncate`: delete the current tenancy's rows first, then insert the new
  set. Each run replaces the previous data for that tenancy. Other tenancies'
  rows in the same table are never touched.

```bash
posturecollect --mode truncate
```

### S3

Set `POSTURE_S3_BUCKET` to upload each completed Parquet file to S3.

`boto3` must be installed (`pip install posture[s3]`). AWS credentials are
read from the standard boto3 chain: `AWS_ACCESS_KEY_ID` /
`AWS_SECRET_ACCESS_KEY` environment variables, `~/.aws/credentials`, or an
instance/task role.

```bash
POSTURE_S3_BUCKET=my-bucket posturecollect
```

Set `POSTURE_S3_PREFIX` to place objects under a key prefix:

```bash
POSTURE_S3_BUCKET=my-bucket POSTURE_S3_PREFIX=posture/daily posturecollect
```

### GCS

Set `POSTURE_GCS_BUCKET` to upload each completed Parquet file to Google Cloud Storage.

`google-cloud-storage` must be installed (`pip install posture[gcs]`). GCS credentials
are read from the standard Application Default Credentials chain: `GOOGLE_APPLICATION_CREDENTIALS`,
`gcloud auth application-default login`, or an attached service account.

```bash
POSTURE_GCS_BUCKET=my-bucket posturecollect
```

Set `POSTURE_GCS_PREFIX` to place objects under a key prefix.

### Write mode for object storage

`--mode` (or `POSTURE_MODE`) applies to object storage as well as databases:

- `append` (default): Hive-partitioned layout, one object per run:
  `[prefix/]<stem>/year=YYYY/month=MM/day=DD/<stem>.parquet`.
  Athena, Glue crawlers, Spark, BigQuery external tables and dbt all discover
  `year`/`month`/`day` as partition columns automatically — no manual partition
  registration needed.
- `truncate`: flat key `[prefix/]<stem>.parquet`, overwritten each run.

```bash
POSTURE_S3_BUCKET=my-bucket posturecollect
# append (default):
#   s3://my-bucket/crowdstrike_hosts/year=2026/month=01/day=15/crowdstrike_hosts.parquet
# truncate:
#   s3://my-bucket/crowdstrike_hosts.parquet
```

### Per-backend mode overrides

`POSTURE_MODE` sets the default for every backend. Each backend can override it
independently with its own variable — useful when you want different retention
behaviour per destination:

| Variable | Backend |
|---|---|
| `POSTURE_S3_MODE` | S3 |
| `POSTURE_GCS_MODE` | GCS |
| `POSTURE_POSTGRES_MODE` | Postgres |
| `POSTURE_BIGQUERY_MODE` | BigQuery |
| `POSTURE_SNOWFLAKE_MODE` | Snowflake |

A per-backend variable takes precedence over `POSTURE_MODE` when set; otherwise
the global value applies.

```bash
# Archive full history to GCS (Hive-partitioned), keep only latest in BigQuery
POSTURE_MODE=append              # GCS gets stem/year=YYYY/month=MM/day=DD/ layout
POSTURE_BIGQUERY_MODE=truncate   # BigQuery is always replaced with the latest run
POSTURE_GCS_BUCKET=my-archive-bucket
POSTURE_BIGQUERY_PROJECT_ID=my-project
POSTURE_BIGQUERY_DATASET_ID=posture
posturecollect
```

### Combining backends

All active backends write in the same run. Set multiple backends' variables
and all of them receive the data once the local file is complete:

```bash
POSTURE_S3_BUCKET=my-bucket \
POSTURE_POSTGRES_DSN=postgresql://user:password@host:5432/db \
posturecollect
```

### Environment variable reference

| Variable | Backend | Does |
|---|---|---|
| `POSTURE_MODE` | All backends | Default write mode: `append` (default) or `truncate` |
| `POSTURE_S3_MODE` | S3 | Override mode for S3 only |
| `POSTURE_GCS_MODE` | GCS | Override mode for GCS only |
| `POSTURE_POSTGRES_MODE` | Postgres | Override mode for Postgres only |
| `POSTURE_BIGQUERY_MODE` | BigQuery | Override mode for BigQuery only |
| `POSTURE_SNOWFLAKE_MODE` | Snowflake | Override mode for Snowflake only |
| `POSTURE_S3_BUCKET` | S3 | Bucket name; activates S3 upload when set |
| `POSTURE_S3_PREFIX` | S3 | Optional key prefix under the bucket |
| `POSTURE_GCS_BUCKET` | GCS | Bucket name; activates GCS upload when set |
| `POSTURE_GCS_PREFIX` | GCS | Optional object prefix under the bucket |
| `POSTURE_POSTGRES_DSN` | Postgres | Connection string (alternative to discrete keys) |
| `POSTURE_POSTGRES_HOST` | Postgres | Hostname |
| `POSTURE_POSTGRES_PORT` | Postgres | Port (default 5432) |
| `POSTURE_POSTGRES_DBNAME` | Postgres | Database name |
| `POSTURE_POSTGRES_USER` | Postgres | Username |
| `POSTURE_POSTGRES_PASSWORD` | Postgres | Password |
| `POSTURE_BIGQUERY_PROJECT_ID` | BigQuery | GCP project ID |
| `POSTURE_BIGQUERY_DATASET_ID` | BigQuery | Dataset name |
| `POSTURE_SNOWFLAKE_ACCOUNT` | Snowflake | Account identifier |
| `POSTURE_SNOWFLAKE_DATABASE` | Snowflake | Database name |
| `POSTURE_SNOWFLAKE_SCHEMA` | Snowflake | Schema name |
| `POSTURE_SNOWFLAKE_AUTHENTICATOR` | Snowflake | Authentication method |
| `POSTURE_SNOWFLAKE_USER` | Snowflake | Username (when not using SSO) |
| `POSTURE_SNOWFLAKE_PASSWORD` | Snowflake | Password (when not using SSO) |

## Record the hosts a run connects to

For anyone running posture where outbound traffic is filtered: a Snowflake stored
procedure, a corporate egress proxy, a locked-down VPC. Those need every `host:port`
allowed before posture can run, and `--record-hosts` produces that list.

A fixed list cannot be complete. Some hosts come from your own settings (Okta's
`domain`, for example). Others come from the vendor: CrowdStrike switches to a regional
host after login, and an API can redirect or return links to other hosts. So posture
records what a real run contacts instead of declaring hosts for each collector.

### Before you start

- A machine with open outbound access for the length of one run, such as a laptop or a
  CI runner.
- The same credentials and settings you will use in production. This is a real
  collection, so it needs them.

### Steps

1. Run `posturecollect` with the same selection as production, plus `--record-hosts`.
   Send the list to a file, and point `--output` at a throwaway directory, because the run
   still writes its parquet files:

    ```bash
    posturecollect --include okta crowdstrike --output ./egress-probe --record-hosts > hosts.txt
    ```

2. Open `hosts.txt`. It holds one `host:port` per line, each listed once and sorted.
   Logs and the summary table go to stderr, so they do not end up in the file.
3. Add every line to your allow list. For Snowflake, put them in a network rule and
   attach it to an external access integration:

    ```sql
    CREATE NETWORK RULE posture_egress
      TYPE = HOST_PORT
      MODE = EGRESS
      VALUE_LIST = ('<host-1>:443', '<host-2>:443');

    CREATE EXTERNAL ACCESS INTEGRATION posture_access
      ALLOWED_NETWORK_RULES = (posture_egress)
      ENABLED = TRUE;
    ```

    Replace the values with the lines from `hosts.txt`. Snowflake treats a host with no
    port as port 443, and accepts `:443` written out. See Snowflake's
    [CREATE NETWORK RULE](https://docs.snowflake.com/en/sql-reference/sql/create-network-rule)
    and
    [CREATE EXTERNAL ACCESS INTEGRATION](https://docs.snowflake.com/en/sql-reference/sql/create-external-access-integration)
    pages. The second also shows an integration attached to a Python function.

### Check it worked

Run a source that needs no credentials, such as `endoflife`:

```bash
posturecollect --include endoflife --output ./egress-probe --record-hosts
```

```text
endoflife.date:443
pypi.org:443
```

`pypi.org:443` is posture's own [update check](usage.md#update-check). Set
`POSTURE_VERSION_CHECK=0` to switch the check off, and it no longer appears. If you
leave it blocked instead, the check fails quietly and the run carries on.

### What is recorded

`--record-hosts` records the host and port of every connection the run opens, and
nothing else. It never keeps a URL, path, query string or token. It watches the name
lookup that a connection makes first, so it covers posture's own requests and any
library that resolves names through Python's standard `socket.getaddrinfo`, as
`requests` and the vendor SDKs built on it do. A host is listed even when the request
that follows fails. If an HTTP or HTTPS proxy is configured, the run connects to the proxy, so the
proxy is what is listed and the destination is not.

### What it can miss

- Anything the run did not contact. Select every source and table you will use in
  production. A table you left out is missing from the list, and so is a host that only
  an error path would reach.
- Hosts a vendor chooses while the run is going. A region, or a download link, can
  differ from one run to the next. If a vendor documents its hosts, check your list against them.
- Storage backends. If `POSTURE_S3_BUCKET`, `POSTURE_POSTGRES_DSN` or similar
  are set, `posturecollect` contacts those services too and their hosts will appear in
  the list. If a backend is not active during the probe run, its hosts will not be listed,
  so run with the same backend variables you use in production.

`--record-hosts` has no effect with `--catalog`, `--variables`, `--schema` or
`--dry-run`, because those exit before anything is collected. If a source fails, the run
still prints the list and exits non-zero, as it does without the flag.
