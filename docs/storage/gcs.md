# GcsStorage

For anyone writing collected data with the `gcs` backend: its configuration and a write example.

[Back to the index](index.md)

## Environment variables

| Config key | Environment variable |
| --- | --- |
| `bucket` | `POSTURE_GCS_BUCKET` |


## Example

```python
from posture import write_storage

write_storage(df, "gcs", "table_name", config={"bucket": "..."})
```

For a paginated collection, use `open_storage()` and call `write_page()` once per page instead:

```python
from posture import open_storage

store = open_storage("gcs", config={"bucket": "..."})
for page in ccm.collect_page("table_name"):
    store.write_page(page, "table_name", mode="truncate")
```