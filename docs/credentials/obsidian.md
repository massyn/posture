# Obsidian Security credential setup

[Back to the Obsidian Security collector page](../collectors/obsidian.md)

These steps create a dedicated, read-only API token for the CCM integration.

## Create the API token

* Log in to the Obsidian Security console as an admin.
* Go to **Settings** > **API Tokens** (or **Integrations** > **API Access**,
  depending on console version).
* If Obsidian's role model supports a dedicated read-only/viewer role,
  provision a separate user in that role first and generate the token under
  that user rather than an admin account, because Obsidian's API tokens otherwise
  inherit the generating user's own permissions.
* Select **Generate Token**, name it `CCM - Read Only`.
* Copy the token value immediately. It is only shown once.

## Record the credentials

Store the following value securely. It maps directly to the collector's
required config:

| Value | Config key | Environment variable |
| --- | --- | --- |
| API Token | `token` | `OBSIDIAN_TOKEN` |
| Endpoint (optional; only if not on the default host) | `endpoint` | `OBSIDIAN_ENDPOINT` |

`endpoint` defaults to `https://api.obsec.io/v1/gql` when unset.

## Check it worked

Set `OBSIDIAN_TOKEN` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("obsidian", record_limit=5)
print(ccm.collect("posture_rules").head())
```

A table of rows means the credential works. See the [Obsidian Security collector page](../collectors/obsidian.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/obsidian.md). |
