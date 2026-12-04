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
posturecollect --debug                           # verbose debug-level logging
posturecollect --env .env.nonprod                # read settings from this file instead of .env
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
