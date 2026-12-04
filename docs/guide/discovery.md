# Discovering what's available

For developers who need to list sources, resources and storage backends at runtime.

```python
from posture import catalog

catalog()
# {
#   "crowdstrike": {
#     "required_config": {"client_id": "CROWDSTRIKE_CLIENT_ID", "client_secret": "CROWDSTRIKE_CLIENT_SECRET"},
#     "resources": {
#       "hosts": {"derived_from": None, "columns": ["client_id", "device_id", ...]},
#       "vulnerability_remediations": {"derived_from": "vulnerabilities", "columns": [...]},
#       ...
#     },
#   },
#   "knowbe4": {...},
#   ...
# }
```

`catalog()` never instantiates a collector, never touches the network, and needs no
credentials. It reads sources, required config (as constructor key and env var), and
resources (including which are derived, and their declared columns) straight off the
registered `Collector` classes. It only reports *required* config. Optional knobs
(e.g. `region`, `base_url`) aren't tracked as data, so check a source's page in
[its collector page](../collectors/index.md) for those.

`catalog()` also takes an optional `filter`, reading `os.environ` to narrow the result
for a universal collector cycling through sources:

- `catalog()` (default): every registered source, unconditionally.
- `catalog(filter="environment")`: only sources that require credentials and have every
  required env var set right now. A no-auth source (e.g. a public API with no required
  config) is excluded here even though it would technically run. This is the lever to
  deliberately skip no-auth sources in a cycle-through-all run.
- `catalog(filter="runnable")`: everything that would actually work if collected right
  now: the `"environment"` set, plus every no-auth source.

`runnable_sources()` is a thin wrapper for `catalog(filter="runnable")`:

```python
from posture import runnable_sources

runnable_sources()
# same shape as catalog(), but only sources ready to run in the current environment
```

`storage_catalog()` is the same idea for the storage layer:

```python
from posture import storage_catalog

storage_catalog()
# {
#   "csv":      {"class_name": "CsvStorage", "required_config": {"path": "POSTURE_CSV_PATH"}, "optional_config": {}},
#   "postgres": {"class_name": "PostgresStorage", "required_config": {}, "optional_config": {"dsn": "POSTURE_POSTGRES_DSN", "host": "POSTURE_POSTGRES_HOST", ...}},
#   ...
# }
```

The guarantees are the same: no instantiation, no writes, no credentials needed. Postgres's config
keys all show up as *optional* here even though one specific combination (`dsn` alone,
or all of `host`/`dbname`/`user`/`password`) is actually required. That either/or logic
lives in `PostgresStorage.__init__`, not in a flat required/optional key list.
