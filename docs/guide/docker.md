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

`POSTURE_OUTPUT` is already set to `/data` in the image. See [Command line](cli.md) for the full list.

Anything after the image name is passed to `posturecollect` as flags:

```bash
docker run --rm --env-file .env massyn/posture --variables
docker run --rm --env-file .env -v "$PWD/output:/data" massyn/posture --include github.repositories
```

## Load the data into Postgres

`posturecollect` writes parquet only. To put a table in a database, run a short Python script in the same image: posture's [storage backends](../storage/index.md) do the writing, and the Postgres backend reads its connection from environment variables.

Save this as `load.py`:

```python
from posture import CCM
from posture.storage import write_storage

ccm = CCM("endoflife")
for table in ("products", "cycles"):
    write_storage(
        ccm.collect(table),
        "postgres",
        f"endoflife_{table}",
        schema=ccm.column_types(table),
    )
    print("loaded", table)
```

To try it, start a throwaway Postgres container on its own Docker network, then run the script in the posture image on the same network. In PowerShell, end each line with a backtick instead of `\`.

```bash
docker network create posture-demo
docker run -d --rm --name posture-db --network posture-demo \
  -e POSTGRES_USER=posture -e POSTGRES_PASSWORD=<password> -e POSTGRES_DB=posture \
  postgres:17

docker run --rm --network posture-demo \
  -e POSTURE_POSTGRES_HOST=posture-db \
  -e POSTURE_POSTGRES_DBNAME=posture \
  -e POSTURE_POSTGRES_USER=posture \
  -e POSTURE_POSTGRES_PASSWORD=<password> \
  -v "$PWD/load.py:/load.py:ro" \
  --entrypoint python massyn/posture /load.py
```

Check the rows arrived:

```bash
docker exec posture-db psql -U posture -d posture -c "select count(*) from endoflife_products"
```

Clean up with `docker rm -f posture-db` and `docker network rm posture-demo`.

For an existing database, leave out the throwaway container and network, and set `POSTURE_POSTGRES_HOST` (and `POSTURE_POSTGRES_PORT` if it is not 5432) to that server. You can give a single `POSTURE_POSTGRES_DSN` instead of the separate settings. To load a different source, change the source and table names in `load.py` and add `--env-file .env` to pass its credentials.

## What the image does not include

The image carries posture's core dependencies only. Sources that need an optional extra do not run in it: Tenable (`tenableio`, `tenablesc`), Salesforce, Google Workspace and GCP Security Command Center. The cloud storage backends (S3, GCS, BigQuery, Snowflake) are left out for the same reason. To add one, build your own image from this one: switch to `USER root`, run `pip install` for the packages listed under that extra in `pyproject.toml`, then switch back to `USER posture`.

## Build the image yourself

From a checkout of the repository:

```bash
docker build -t posture .
```
