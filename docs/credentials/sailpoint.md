# SailPoint Identity Security Cloud credential setup

[Back to the SailPoint Identity Security Cloud collector page](../collectors/sailpoint.md)

This targets Identity Security Cloud (ISC, the cloud SaaS product formerly
IdentityNow), not self-hosted IdentityIQ, a different product entirely.
These steps create a Personal Access Token (PAT), which is what ISC's REST
API actually authenticates against under the hood; despite the name it
behaves as a client ID/secret pair suitable for a service integration, not
only an interactive user credential. PATs inherit the creating user's
access, so create them under a dedicated service account provisioned with
the minimum admin capability ISC's role model allows (a read-only or
reporting-scoped admin role, if your org has one) rather than a personal
admin account.

## Create the service account

* Log in to Identity Security Cloud as an administrator.
* Provision a dedicated user for the integration (e.g. `ccm-readonly`) via
  **Admin** > **Identities**, or use an existing dedicated service identity
  if your org already provisions those centrally.
* Assign that identity the narrowest admin capability your ISC tenant
  offers for reading identities/accounts/access profiles/roles. Check
  **Admin** > **Global** > **Security Settings** > **Global Access Control**
  for the available role/workgroup options in your tenant, since ISC's
  built-in role names vary by deployment.

## Generate the Personal Access Token

* Sign in to ISC **as the service account** (the token inherits the
  creating account's access).
* Select the account/profile menu (top right) > **Preferences**.
* Select **Personal Access Tokens** in the left navigation.
* Select **New Token**, enter a description of `CCM - Read Only`, and
  select **Create Token**.
* Copy the **Client ID** and **Secret** immediately. The secret is only
  shown once.

## Record the credentials

Store the following values securely. These map directly to the collector's
required config:

| Value | Config key | Environment variable |
| --- | --- | --- |
| ISC tenant base URL (e.g. `https://yourtenant.api.identitynow.com`) | `base_url` | `SAILPOINT_BASE_URL` |
| Client ID | `client_id` | `SAILPOINT_CLIENT_ID` |
| Secret | `client_secret` | `SAILPOINT_CLIENT_SECRET` |

**Caveat:** ISC limits each user to 10 Personal Access Tokens. If the
service account already has tokens for other integrations, delete unused
ones before creating this one. Confirm the exact minimum-privilege
role/workgroup available for the service account against your own tenant's
admin console, as ISC's role model isn't uniform across orgs.

## Check it worked

Set `SAILPOINT_BASE_URL`, `SAILPOINT_CLIENT_ID`, `SAILPOINT_CLIENT_SECRET` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("sailpoint", record_limit=5)
print(ccm.collect("access_profiles").head())
```

A table of rows means the credential works. See the [SailPoint Identity Security Cloud collector page](../collectors/sailpoint.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/sailpoint.md). |
