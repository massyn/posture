# Development

For contributors changing posture itself.

```bash
pip install -e ".[dev]"
pytest
ruff check src tests
black src tests
```

This repo ships a pre-commit hook (`.githooks/pre-commit`) that regenerates
`docs/collectors/index.md`, `docs/collectors/*.md` and `docs/storage/*.md` via `scripts/build_schema.py` before
every commit, so those generated docs never drift from `catalog()`. Enable it
once per clone:

```bash
git config core.hooksPath .githooks
```

## Checks before you push

CI runs these on every push and pull request, so run them locally first:

```bash
python -m ruff check src/ tests/
python -m black --check src/ tests/
pytest
```

Build the documentation site with `mkdocs build --strict`, which fails on a broken link. Install the tools with `pip install --require-hashes --only-binary :all: -r requirements-docs.txt`.

## Version bumps

The version lives in three places, and a bump changes all three in the same commit:

- `version` in `pyproject.toml`
- `__version__` in `src/posture/__init__.py`
- the hardcoded string in `tests/test_posture.py::test_version`

Every merge to `main` publishes a release. If the version in the repository is higher than the one on PyPI, it is released as it is. Otherwise the publish run releases the PyPI version plus 0.0.1. That version is committed only to its `v<version>` tag, never to `main`, so the version in the repository can be behind PyPI. Bump by hand only for a minor or major release, starting from the latest version on PyPI: raising the minor version resets the patch to zero. CI fails if the three places disagree.

## Pre-release smoke test

Unit tests mock the vendors. Before a release ships, CI also runs a real extraction against
live services, so a change that still passes its tests but no longer pulls data is caught
before it reaches PyPI. The `smoke-test` job in `.github/workflows/publish.yml` runs
`scripts/smoke_test.py`, which:

1. Runs `posturecollect --include <sources> --record-hosts` into a temporary directory and
   shows its whole output, including the summary table and the hosts it connected to.
2. Lists every parquet file with its row count and size, and the total.
3. Fails if `posturecollect` reported any failed table, or if a source wrote no readable,
   non-empty parquet file. A single empty table writes no file, so the check is per source.
   A table that failed with an HTTP 500 Internal Server Error is the exception: the vendor is
   at fault, so the test logs a warning and passes, unless something else failed too.
4. Deletes the directory, whatever the result. Nothing is uploaded as an artifact.

The `docker` job in the same workflow builds the container image on every pull request and
pushes it to Docker Hub as `massyn/posture` on every merge to `main`, or when the
workflow is run by hand on `main`. The token in
`DOCKER_TOKEN` must be able to push, so give it **Read & Write** access, not read-only.

The Docker image installs from `requirements-docker.txt`, which is the same lock with every optional extra added. Compile it on Linux (for example inside `python:3.13-slim`) so platform-specific packages resolve for the image:

```bash
pip-compile --allow-unsafe --generate-hashes --strip-extras --output-file=requirements-docker.txt \
  --extra tenableio --extra tenablesc --extra salesforce --extra google_workspace \
  --extra gcp_security_command_center --extra gcs --extra s3 --extra bigquery --extra snowflake \
  pyproject.toml
```

To rebuild the image without a PyPI release, run the **Publish to PyPI** workflow by hand from the Actions tab on `main`. Only the Docker job pushes.

The smoke test installs from `requirements-smoke.txt`, which is hash-locked so a new release cannot change what runs with the secrets. Regenerate it when a dependency in `pyproject.toml` changes:

```powershell
pip-compile --generate-hashes --output-file=requirements-smoke.txt --strip-extras pyproject.toml
```

The sources are `macadmins` and `endoflife` (no credentials) plus `cloudflare`, `github`,
`uptimerobot`, `sonarcloud`, `healthchecks`, `docker` and `mailgun`. The job runs on pull
requests only, never on `main`, so every change is tested before it merges and releases. Make `smoke-test` a required status check in the "Protect
main" ruleset so a branch cannot merge unless it passed. GitHub only offers a check for
selection once it has run, so add it after the first pull request that runs it. Fork and
Dependabot pull requests skip the job, because GitHub does not give them repository
secrets, and a skipped job does not block a merge.

Run it yourself with the credentials in your environment or `.env`, optionally narrowing the
sources:

```bash
python scripts/smoke_test.py
python scripts/smoke_test.py --include macadmins endoflife
```

### Repository secrets

Create these as Actions secrets on the repository. A missing one makes its source fail, and
so the job fails.

| Secret | Environment variable it sets | Source |
|--------|------------------------------|--------|
| `CLOUDFLARE_API_TOKEN` | `CLOUDFLARE_API_TOKEN` | `cloudflare` |
| `POSTURE_GITHUB_TOKEN` | `GITHUB_TOKEN` | `github` |
| `UPTIME_ROBOT_TOKEN` | `UPTIME_ROBOT_TOKEN` | `uptimerobot` |
| `SONARCLOUD_TOKEN` | `SONARCLOUD_TOKEN` | `sonarcloud` |
| `SONARCLOUD_ORGANIZATION` | `SONARCLOUD_ORGANIZATION` | `sonarcloud` |
| `HEALTHCHECKS_TOKEN` | `HEALTHCHECKS_TOKEN` | `healthchecks` |
| `DOCKER_USERNAME` | `DOCKER_USERNAME` | `docker` |
| `DOCKER_TOKEN` | `DOCKER_TOKEN` | `docker` |
| `MAILGUN_API_KEY` | `MAILGUN_API_KEY` | `mailgun` |

GitHub does not allow a secret name that starts with `GITHUB_`, so the GitHub token is stored
as `POSTURE_GITHUB_TOKEN` and the job passes it to posture as `GITHUB_TOKEN`. Give the token
read access to everything the `github` tables list.

To create them all from a `.env` file, copy only these keys into a temporary file, rename the
GitHub one, and load that file with `gh secret set --env-file`. This sends the values to
GitHub and prints none of them:

```powershell
$keys = 'CLOUDFLARE_API_TOKEN','GITHUB_TOKEN','UPTIME_ROBOT_TOKEN','SONARCLOUD_TOKEN','SONARCLOUD_ORGANIZATION','HEALTHCHECKS_TOKEN','DOCKER_USERNAME','DOCKER_TOKEN','MAILGUN_API_KEY'
$lines = Get-Content .env | Where-Object { $_ -match "^($($keys -join '|'))=" } | ForEach-Object { $_ -replace '^GITHUB_TOKEN=', 'POSTURE_GITHUB_TOKEN=' }
$tmp = Join-Path $env:TEMP 'posture-secrets.env'
[IO.File]::WriteAllLines($tmp, $lines)
gh secret set --env-file $tmp --repo massyn/posture
Remove-Item $tmp
```

Check the names landed with `gh secret list --repo massyn/posture`. It lists names only.

## Related pages

- [Architecture](../ARCHITECTURE.md) for the design decisions.
- [Writing credentials runbooks](../contributing-credentials.md) for the shape of the setup pages.
- [Collector implementation notes](../implementation-notes.md) for per-source mechanics.
