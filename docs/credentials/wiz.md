# Wiz credential setup

[Back to the Wiz collector page](../collectors/wiz.md)

These steps create a dedicated Wiz Service Account scoped to read-only API
permissions for the CCM integration. Creating a service account requires
Project Admin (or equivalent) access in Wiz; the account itself only needs
read scopes.

## Create the service account

* Log in to the Wiz console as a user with Project Admin (or higher)
  access.
* Navigate to **Settings** > **Access Management** > **Service Accounts**.
* Select **Add Service Account**.
* Name it `CCM - Read Only`.
* Set **Type** to **Custom Integration (GraphQL API)**.
* Under **API Scopes**, grant only:
    * `read:issues`: `cloud_security_issues`
    * `read:resources` (or `read:inventory`, depending on your Wiz
      tenant's current scope naming): `inventory`
    * `read:vulnerabilities`: `vulnerabilities`
* Save. Wiz displays the **Client ID** and **Client Secret** once. Copy
  both immediately; if you navigate away before saving the secret, you
  must delete and recreate the service account to get a new one.

## Record the credentials

Store the following values securely. These map directly to the collector's
required config:

| Value | Config key | Environment variable |
| --- | --- | --- |
| Client ID | `client_id` | `WIZ_CLIENT_ID` |
| Client Secret | `client_secret` | `WIZ_CLIENT_SECRET` |
| Tenant GraphQL API endpoint (tenant/region-specific, shown in Wiz's API docs page for your tenant) | `api_endpoint` | `WIZ_API_ENDPOINT` |

`token_url` (`WIZ_TOKEN_URL`) is optional. Only set it if your tenant is
provisioned on Cognito rather than Wiz's default shared Auth0 endpoint
(Wiz's own console/docs for your tenant will indicate which).

**Caveat:** Wiz's exact scope names for reading cloud inventory
(`read:resources` vs. `read:inventory`) vary by source and Wiz product
version. Confirm the current option list shown in your own tenant's
Service Account creation screen before assuming the exact string above.

## Check it worked

Set `WIZ_CLIENT_ID`, `WIZ_CLIENT_SECRET`, `WIZ_API_ENDPOINT` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("wiz", record_limit=5)
print(ccm.collect("cloud_security_issues").head())
```

A table of rows means the credential works. See the [Wiz collector page](../collectors/wiz.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/wiz.md). |
