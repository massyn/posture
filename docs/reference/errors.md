# Errors

For anyone writing a script around posture who needs to know what to catch.

Every exception inherits from `PostureError` and carries structured attributes, so a wrapper can build an alert from fields instead of parsing message text. posture never swallows an error and carries on: if collection fails, an exception is raised and no partial data is returned.

```python
from posture import CCM, IncompleteCollection, AuthenticationError

try:
    df = CCM("crowdstrike").collect("hosts")
except AuthenticationError as err:
    print(err.source, err.hint)
except IncompleteCollection as err:
    print(err.source, err.resource, err.records_so_far)
```

## Collection errors

| Exception | Raised when | Attributes |
|-----------|-------------|------------|
| `PostureError` | Base class of everything below. Catch this to handle any posture failure. | `source` |
| `AuthenticationError` | A collector fails to authenticate with its source. | `source`, `hint` |
| `RateLimitExhausted` | Retries against a rate limit run out. | `source`, `resource`, `records_so_far` |
| `IncompleteCollection` | A pull dies part way through pagination after retries are exhausted. Treat it as "no data", never "some data". | `source`, `resource`, `records_so_far` |
| `ResourceUnknown` | A collector is asked for a resource it does not declare, or `report()` is called before the resource has been collected. | `source`, `resource` |
| `SourceUnknown` | `CCM()` is given a source name with no registered collector. Also a `ValueError`. | `source` |

## Storage errors

All storage exceptions inherit from `StorageError`, which inherits from `PostureError`.

| Exception | Raised when |
|-----------|-------------|
| `StorageError` | Base class of the storage exceptions. |
| `StorageConfigError` | A backend config or `write()` argument is invalid: a missing required key, an unknown `mode`, or an unknown backend name. Also a `ValueError`. |
| `StorageWriteError` | A write to the target fails. The original driver exception is kept as `__cause__`. |

## Related pages

- [Usage](../guide/usage.md) for `collect()` and `collect_page()`, which raise these.
- [Storage](../guide/storage.md) for the backends behind the storage errors.
