# Examples

For developers who want working code to copy.

## Export Crowdstrike hosts to local JSON

```python
from posture import CCM, write_storage

# CROWDSTRIKE_CLIENT_ID / CROWDSTRIKE_CLIENT_SECRET must be set in the environment
ccm = CCM("crowdstrike")
df = ccm.collect("hosts")

write_storage(df, "json", "hosts", config={"path": "output"}, mode="truncate")

print(f"Wrote {len(df)} hosts to output/default/hosts.json")
```

## A full extraction script to copy

This is a heavily commented starting point. Copy it into your own project and delete what you don't need. It shows the three scopes (`extract_all`, `extract_collector`, `extract_table`), a `store()` you point at Parquet, CSV, or Postgres, and a CLI entrypoint with commented Airflow-DAG and Databricks blocks to swap in.

```python
--8<-- "examples/extract_template.py"
```
