# posture

Runtime-agnostic Python library for CCM (Continuous Control Monitoring) data collection.
The entire contract: credentials in, DataFrame out. Runs unchanged in Docker, Airflow,
Databricks. The library never knows or cares where it executes.

[![Publish to PyPI](https://github.com/massyn/posture/actions/workflows/publish.yml/badge.svg)](https://github.com/massyn/posture/actions/workflows/publish.yml)
![PyPI Version](https://img.shields.io/pypi/v/posture) ![PyPI Downloads](https://img.shields.io/pypi/dd/posture)

Documentation: https://massyn.github.io/posture/

## Installation

```bash
pip install posture
```

Or run it as a container: `docker run --rm --env-file .env -v "$PWD/output:/data" massyn/posture`.

Credentials come from environment variables or a `.env` file in the current directory,
for example:

```
# .env
CROWDSTRIKE_CLIENT_ID=xxx
CROWDSTRIKE_CLIENT_SECRET=xxx
```

## Usage

```python
from posture import CCM, write_storage

ccm = CCM("crowdstrike")        # credentials from CROWDSTRIKE_* env vars
df = ccm.collect("hosts")       # always a complete pandas DataFrame

write_storage(df, "parquet", "hosts", config={"path": "output"})
```

`collect()` returns a complete `pandas.DataFrame` for the resource, or raises. There is
no such thing as a partial snapshot in this library.

To pull everything you have credentials for straight to Parquet with no code:

```bash
posturecollect
```

## Development

```bash
pip install -e ".[dev]"
pytest
ruff check src tests
black src tests
```
