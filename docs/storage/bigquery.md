# BigQueryStorage

For anyone writing collected data with the `bigquery` backend: its configuration and a write example.

[Back to the index](index.md)

## Environment variables

| Config key | Environment variable |
| --- | --- |
| `project_id` | `POSTURE_BIGQUERY_PROJECT_ID` |
| `dataset_id` | `POSTURE_BIGQUERY_DATASET_ID` |


## Example

```python
from posture import write_storage

write_storage(df, "bigquery", "table_name", config={"project_id": "...", "dataset_id": "..."})
```

For a paginated collection, use `open_storage()` and call `write_page()` once per page instead:

```python
from posture import open_storage

store = open_storage("bigquery", config={"project_id": "...", "dataset_id": "..."})
for page in ccm.collect_page("table_name"):
    store.write_page(page, "table_name", mode="truncate")
```