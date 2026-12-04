# cve-db credential setup

[Back to the cve-db collector page](../collectors/cve_db.md)

No credentials needed. [cve-db](https://cve-db.pages.dev) is a free,
unauthenticated static export of NVD CVE data. There is nothing to
provision in a vendor console.

## Optional: mirroring the export elsewhere

`base_url` (config key / `CVE_DB_BASE_URL`, default
`https://cve-db.pages.dev`) points the collector at a different host serving
the same `manifest.json` shape. This is useful only if you mirror the export
yourself.

## Record the credentials

| Value | Config key | Environment variable |
| --- | --- | --- |
| Base URL (optional) | `base_url` | `CVE_DB_BASE_URL` |

## Check it worked

Set the source's settings in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("cve_db", record_limit=5)
print(ccm.collect("cve_cpe").head())
```

A table of rows means the credential works. See the [cve-db collector page](../collectors/cve_db.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/cve_db.md). |
