# Run posture in Docker

For anyone who wants to run `posturecollect` without installing Python. You need Docker, and credentials for any source that needs them. The image runs [`posturecollect`](cli.md) and takes its settings from environment variables.

The image is `massyn/posture` on Docker Hub. Each release is tagged with its version number (for example `1.20.0`) and `latest`.

## Run it

This pulls the endoflife.date data, which needs no credentials, and writes it to an `output` folder:

```bash
docker run --rm -e POSTURE_INCLUDE=endoflife -v "$PWD/output:/data" massyn/posture
```

In PowerShell, use `${PWD}` in place of `$PWD`.

The container writes its parquet files to `/data`, so the folder you mount there receives them:

```text
output/
  endoflife_cycles.parquet
  endoflife_products.parquet
```

On Linux the container runs as user 10001, which may not be able to write to your folder. Add `--user "$(id -u):$(id -g)"` to the command to run as yourself.

## Pass credentials and settings

Every source reads its credentials from environment variables, the same ones the [collector pages](../collectors/index.md) list. Put them in a file and pass the file to Docker:

```bash
# .env
GITHUB_TOKEN=<your-token>
HEALTHCHECKS_TOKEN=<your-token>
```

```bash
docker run --rm --env-file .env -v "$PWD/output:/data" massyn/posture
```

With no other settings, posturecollect collects every source that has all of its variables set. The image never contains credentials: you supply them each time you run it.

The `posturecollect` settings are environment variables too:

| Variable | Does |
| --- | --- |
| `POSTURE_INCLUDE` | Collect only these sources or `source.table` names, separated by commas or spaces |
| `POSTURE_ALSO` | Collect these as well as the default set |
| `POSTURE_EXCLUDE` | Skip these |
| `POSTURE_HISTORY` | Write one dated file per table per day instead of overwriting |
| `POSTURE_THREAD` | How many sources to collect at once (default 3) |
| `POSTURE_MODE` | Default write mode for all backends: `append` (default) or `truncate` |
| `POSTURE_S3_MODE` | Override write mode for S3 only |
| `POSTURE_GCS_MODE` | Override write mode for GCS only |
| `POSTURE_POSTGRES_MODE` | Override write mode for Postgres only |
| `POSTURE_BIGQUERY_MODE` | Override write mode for BigQuery only |
| `POSTURE_SNOWFLAKE_MODE` | Override write mode for Snowflake only |
| `POSTURE_S3_BUCKET` | Upload each Parquet file to this S3 bucket after writing |
| `POSTURE_S3_PREFIX` | Optional key prefix for S3 uploads |
| `POSTURE_GCS_BUCKET` | Upload each Parquet file to this GCS bucket after writing |
| `POSTURE_GCS_PREFIX` | Optional object prefix for GCS uploads |
| `POSTURE_POSTGRES_DSN` | Stream each table to Postgres after writing (or use discrete host/dbname/user/password keys) |
| `POSTURE_BIGQUERY_PROJECT_ID` | Stream each table to BigQuery after writing (also set `POSTURE_BIGQUERY_DATASET_ID`) |
| `POSTURE_SNOWFLAKE_ACCOUNT` | Stream each table to Snowflake after writing (also set database/schema/authenticator) |

`POSTURE_OUTPUT` is already set to `/data` in the image. See [Command line: storage backends](cli.md#write-to-additional-storage-backends) for the full list of storage variables.

Anything after the image name is passed to `posturecollect` as flags:

```bash
docker run --rm --env-file .env massyn/posture --variables
docker run --rm --env-file .env -v "$PWD/output:/data" massyn/posture --include github.repositories
```

## Write to Postgres

Set the Postgres connection variables and `posturecollect` writes directly to your database, alongside the local Parquet files, with no extra script needed.

To try it, start a throwaway Postgres container on its own Docker network. In PowerShell, end each line with a backtick instead of `\`.

```bash
docker network create posture-demo
docker run -d --rm --name posture-db --network posture-demo \
  -e POSTGRES_USER=posture -e POSTGRES_PASSWORD=<password> -e POSTGRES_DB=posture \
  postgres:17

docker run --rm --network posture-demo \
  -e POSTURE_INCLUDE=endoflife \
  -e POSTURE_POSTGRES_HOST=posture-db \
  -e POSTURE_POSTGRES_DBNAME=posture \
  -e POSTURE_POSTGRES_USER=posture \
  -e POSTURE_POSTGRES_PASSWORD=<password> \
  massyn/posture
```

Check the rows arrived:

```bash
docker exec posture-db psql -U posture -d posture -c "select count(*) from endoflife_products"
```

Clean up with `docker rm -f posture-db` and `docker network rm posture-demo`.

For an existing database, leave out the throwaway container and network, and set `POSTURE_POSTGRES_HOST` (and `POSTURE_POSTGRES_PORT` if it is not 5432) to that server. You can give a single `POSTURE_POSTGRES_DSN` instead of the separate settings.

By default each run appends new rows. Set `POSTURE_MODE=truncate` to replace the previous data instead:

```bash
docker run --rm --env-file .env \
  -e "POSTURE_POSTGRES_DSN=postgresql://<user>:<password>@<host>:5432/<database>" \
  -e POSTURE_MODE=truncate \
  massyn/posture
```

The same pattern works for BigQuery and Snowflake — set their variables and they activate automatically.

### If nothing arrives in Postgres

Read the run's log. posturecollect says which backends are active when it starts, then logs each upload:

```text
INFO Database backends active: postgres (mode=append)
INFO postgres: uploaded 490 record(s) to table endoflife_products (mode=append)
```

A failed upload logs `postgres: upload to table <table> failed` followed by the error, the table shows as failed in the summary, and the run exits with a non-zero code.

| What you see | Cause and fix |
| --- | --- |
| `Database backends active: none` | No connection variable reached the container. The names start with `POSTURE_POSTGRES_` (not `POSTGRES_`, which configures the Postgres server image). Pass them with `-e` or `--env-file`. |
| `Missing required config` | Set `POSTURE_POSTGRES_DSN`, or all of `_HOST`, `_DBNAME` (not `_DATABASE`), `_USER` and `_PASSWORD`. |
| Connection refused on `localhost` or `127.0.0.1` | Inside a container, `localhost` is the container itself. For a database on the same computer, use `host.docker.internal`; on Linux, also add `--add-host=host.docker.internal:host-gateway`. |
| Host name or password rejected, but the value looks right | `--env-file` keeps quotes as part of the value. Write `POSTURE_POSTGRES_PASSWORD=secret`, not `="secret"`. |
| A DSN with `@`, `:`, `/` or `#` in the password fails | Percent-encode those characters in the DSN, or use the separate settings, which need no encoding. |
| No `uploaded` lines at all, and no `Database backends active` line | The local image is old: `docker run` does not update it. Run `docker pull massyn/posture`. |

### Per-backend mode overrides

`POSTURE_MODE` sets the default for every backend. Use `POSTURE_{BACKEND}_MODE` to override it for one backend without changing the others. A common pattern is to archive history to object storage while keeping databases at the latest snapshot only:

```bash
# .env
POSTURE_MODE=append                  # GCS and S3 build up Hive-partitioned history
POSTURE_BIGQUERY_MODE=truncate       # BigQuery always holds just the latest data
POSTURE_GCS_BUCKET=my-archive-bucket
POSTURE_BIGQUERY_PROJECT_ID=my-project
POSTURE_BIGQUERY_DATASET_ID=posture
```

```bash
docker run --rm --env-file .env massyn/posture
```

Valid per-backend override variables: `POSTURE_S3_MODE`, `POSTURE_GCS_MODE`, `POSTURE_POSTGRES_MODE`, `POSTURE_BIGQUERY_MODE`, `POSTURE_SNOWFLAKE_MODE`. Each accepts `append` or `truncate` and takes precedence over `POSTURE_MODE` when set.

See [storage backends](cli.md#write-to-additional-storage-backends) for the full variable list.

## What the image includes

The image carries every optional extra, so all sources and storage backends run in it: Tenable (`tenableio`, `tenablesc`), Salesforce, Google Workspace, GCP Security Command Center, and the S3, GCS, BigQuery and Snowflake storage backends. Postgres and DuckDB are core dependencies. The Python packages are pinned by hash in `requirements-docker.txt`.

## Build the image yourself

From a checkout of the repository:

```bash
docker build -t posture .
```
