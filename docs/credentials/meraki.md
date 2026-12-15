# Cisco Meraki credential setup

[Back to the Cisco Meraki collector page](../collectors/meraki.md)

These steps create a read-only API key. A Meraki API key inherits the access of
the administrator who creates it, so create it from a read-only administrator.

## Create the API key

* In the Meraki dashboard, for each organisation to collect, select
  **Organization** > **Settings** and enable **Dashboard API access**.
* Select **Organization** > **Administrators** and add an administrator for the
  integration (for example `CCM read only`) with **Organization access** set to
  **Read-only**.
* Sign in as that administrator, open **My profile** and, under **API access**,
  select **Generate new API key**.
* Copy the key immediately. It is only shown once.

The key sees every organisation its administrator belongs to. Organisations with
API access disabled are listed in `organizations` but skipped by every other
table, with a warning in the log.

## Record the credentials

| Value | Config key | Environment variable |
| --- | --- | --- |
| API key | `api_key` | `MERAKI_API_KEY` |
| API host (optional) | `endpoint` | `MERAKI_ENDPOINT` |

`endpoint` defaults to `https://api.meraki.com`. Set it only if your
organisation is hosted in a regional Meraki cloud (for example
`api.meraki.cn`).

## Rate limit

Meraki allows about 10 requests per second per organisation, shared between
every API client of that organisation. The per-network tables make one request
per network, so they take longest on large estates.

## Check it worked

Set `MERAKI_API_KEY` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("meraki", record_limit=5)
print(ccm.collect("organizations").head())
```

A table of rows means the credential works. See the [Cisco Meraki collector page](../collectors/meraki.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` or repeated HTTP 401 | The key is wrong or revoked. | Generate a new key. |
| A permission denied error (HTTP 403) | The administrator cannot read this table. | Check the administrator's organisation access. |
| HTTP 404 on every table but `organizations` | Dashboard API access is off, or the organisation is in another region. | Enable API access, or set `endpoint`. |
| A value in the `error` column of `appliance_intrusion` or `appliance_malware` | That network's licence does not include the feature. | No action needed unless you expect the licence to cover it. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/meraki.md). |
