# posture

Runtime-agnostic Python library for CCM (Continuous Control Monitoring) data collection.
The entire contract: credentials in, DataFrame out. Runs unchanged in Docker, Airflow,
Databricks. The library never knows or cares where it executes.

```bash
pip install posture
```

```python
from posture import CCM

ccm = CCM("crowdstrike")      # credentials from CROWDSTRIKE_* env vars
df = ccm.collect("hosts")     # always a complete pandas DataFrame
```

## Where to go next

- [Installation](guide/installation.md): extras for the optional storage backends, and `.env` handling.
- [Usage](guide/usage.md): `collect()`, paginated retrieval for large resources, and the update check.
- [Collectors](collectors/index.md): every supported source, with its environment variables, an example and the column schema of each table.
- [Credentials](collectors/index.md): each collector page links to a step-by-step guide for provisioning read-only credentials.
- [Storage](guide/storage.md): writing DataFrames to files, databases and cloud storage.
- [Command line](guide/cli.md): `posturecollect`, a zero-code way to extract everything to Parquet.
- [Architecture](ARCHITECTURE.md): the collect/parse split, locked design decisions and the manifest schema.
