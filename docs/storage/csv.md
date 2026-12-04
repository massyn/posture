# CsvStorage

For anyone writing collected data with the `csv` backend: its configuration and a write example.

[Back to the index](index.md)

## Environment variables

| Config key | Environment variable |
| --- | --- |
| `path` | `POSTURE_CSV_PATH` |


## Example

```python
from posture import write_storage

write_storage(df, "csv", "table_name", config={"path": "..."})
```

For a paginated collection, use `open_storage()` and call `write_page()` once per page instead:

```python
from posture import open_storage

store = open_storage("csv", config={"path": "..."})
for page in ccm.collect_page("table_name"):
    store.write_page(page, "table_name", mode="truncate")
```