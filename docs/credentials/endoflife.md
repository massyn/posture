# endoflife.date credential setup

[Back to the endoflife.date collector page](../collectors/endoflife.md)

No credentials needed. endoflife.date's API is free and unauthenticated.
There is nothing to provision in a vendor console.

## Scoping collection

Two tables:

* `products`: every product endoflife.date tracks (478 at time of
  writing), one row each. Always unscoped.
* `cycles`: every release cycle, one row per release. With no products
  configured it pulls every product's cycles in a single request
  (`GET /products/full`). To limit it to particular products:
  * `products` (config key / `ENDOFLIFE_PRODUCTS`) sets a default product
    list for every `collect("cycles")` call, separated by commas and/or
    spaces, e.g. `ENDOFLIFE_PRODUCTS="python, ubuntu postgresql"`.
  * `ccm.collect("cycles", products=["python", "ubuntu", "postgresql"])`
    overrides that default for one call (kwargs win over the configured
    default, same rule every other collector's query-dialect kwargs follow).

Valid product ids are the `product` column of the `products` table.

## Record the credentials

| Value | Config key | Environment variable |
| --- | --- | --- |
| Default product list (optional) | `products` | `ENDOFLIFE_PRODUCTS` |

## Check it worked

Set the source's settings in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("endoflife", record_limit=5)
print(ccm.collect("cycles").head())
```

A table of rows means the credential works. See the [endoflife.date collector page](../collectors/endoflife.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/endoflife.md). |
