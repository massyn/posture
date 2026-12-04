# Nullify credential setup

[Back to the Nullify collector page](../collectors/nullify.md)

These steps create a dedicated, read-only service-account token for the CCM
integration, per Nullify's own documented flow
(`docs.nullify.ai/api-reference/api-reference/authentication`).

## Create the service account

* Log in to your Nullify tenant dashboard at `https://app.<TENANT>.nullify.ai`
  (`<TENANT>` is your tenant slug).
* Go to **Configure** > **Service Accounts**.
* Select **Create Service Account**, name it `CCM - Read Only`.
* Copy the token value immediately. Nullify only shows it once in the UI.

Nullify's own docs don't call out a read-only/scoped role for service
accounts distinct from a full admin account. If your tenant's role model
offers one, provision it before generating the token; otherwise the token
inherits whatever access the generating account has.

## Find your GitHub owner id and tenant name

* The API base URL is tenant-specific: `https://api.<TENANT>.nullify.ai`,
  using the same `<TENANT>` slug as the dashboard URL above.
* Every API call is also scoped by `githubOwnerId`, the numeric id of the
  GitHub organisation connected to Nullify. Find it under **Configure** >
  **Integrations** > **GitHub**, or from the GitHub organisation's own
  settings (`https://github.com/organizations/<org>/settings/profile` shows
  the org id in the page's account/API details).

## Record the credentials

Store the following values securely. They map directly to the collector's
required config:

| Value | Config key | Environment variable |
| --- | --- | --- |
| Service Account Token | `token` | `NULLIFY_TOKEN` |
| Tenant API base URL (`https://api.<TENANT>.nullify.ai`) | `endpoint` | `NULLIFY_ENDPOINT` |
| GitHub Owner Id | `github_owner_id` | `NULLIFY_GITHUB_OWNER_ID` |

## Check it worked

Set `NULLIFY_TOKEN`, `NULLIFY_ENDPOINT`, `NULLIFY_GITHUB_OWNER_ID` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("nullify", record_limit=5)
print(ccm.collect("repositories").head())
```

A table of rows means the credential works. See the [Nullify collector page](../collectors/nullify.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/nullify.md). |
