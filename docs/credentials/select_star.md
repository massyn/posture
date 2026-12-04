# Select Star credential setup

[Back to the Select Star collector page](../collectors/select_star.md)

These steps create a dedicated, read-only API token for the CCM
integration.

## Create the API token

* Log in to Select Star as a workspace admin.
* Go to **Settings** > **API** (or **Integrations** > **API Access**,
  depending on workspace plan).
* If Select Star's role model supports a dedicated read-only/viewer role,
  provision a separate user in that role first and generate the token under
  that user rather than an admin account, because Select Star's API tokens
  otherwise inherit the generating user's own permissions.
* Select **Generate Token** (or **Create API Key**), name it
  `CCM - Read Only`.
* Copy the token value immediately.

## Record the credentials

Store the following value securely. It maps directly to the collector's
required config:

| Value | Config key | Environment variable |
| --- | --- | --- |
| API Token | `token` | `SELECTSTAR_TOKEN` |
| Endpoint (optional; only if not on the default SaaS host) | `endpoint` | `SELECTSTAR_ENDPOINT` |

`endpoint` defaults to `https://api.production.selectstar.com` when unset.

## Check it worked

Set `SELECTSTAR_TOKEN` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("select_star", record_limit=5)
print(ccm.collect("databases").head())
```

A table of rows means the credential works. See the [Select Star collector page](../collectors/select_star.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/select_star.md). |
