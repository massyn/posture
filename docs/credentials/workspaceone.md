# Workspace ONE credential setup

[Back to the Workspace ONE collector page](../collectors/workspaceone.md)

These steps create a dedicated OAuth client for the CCM integration.
Workspace ONE UEM's OAuth clients are supported in SaaS environments only
(not on-prem) and are bound to a role and Organization Group at creation
time. Pick the narrowest read-only role your console offers rather than a
full administrator role.

## Create a read-only role (if one doesn't already exist)

* Log in to the Workspace ONE UEM console as an administrator.
* Navigate to **Accounts** > **Administrators** > **Roles**.
* If your environment doesn't already have a read-only role, create one
  (e.g. `CCM - Read Only`) granting **View** access to **Devices** and
  related device-inventory resources only, with no **Manage**/**Edit**/
  **Delete** permissions.

## Create the OAuth client

* Navigate to **Groups & Settings** > **Configurations**.
* Search for `OAuth` and select **OAuth Client Management**.
* Select **Add**.
* Fill in:
    * **Name**: `CCM - Read Only`
    * **Description**: a short note on what this integration is for
    * **Organization Group**: the OG scoping which devices this client can
      see
    * **Role**: the read-only role created above
* Save. Workspace ONE displays the **Client ID** and **Client Secret**
  once. Copy both immediately; the secret cannot be retrieved again.

## Record the credentials

Store the following values securely. These map directly to the collector's
required config:

| Value | Config key | Environment variable |
| --- | --- | --- |
| Client ID | `client_id` | `WORKSPACEONE_CLIENT_ID` |
| Client Secret | `client_secret` | `WORKSPACEONE_CLIENT_SECRET` |
| API server host (your tenant's REST API URL, e.g. `https://asXXX.awmdm.com`) | `api_server` | `WORKSPACEONE_API_SERVER` |

`token_url` (`WORKSPACEONE_TOKEN_URL`) is optional. It defaults to the
APAC OAuth token endpoint (`https://apac.uemauth.workspaceone.com/connect/token`).
**If your tenant isn't hosted in APAC, you must set this explicitly** to
your region's token endpoint (Workspace ONE has separate `na`/`emea`/`apac`
OAuth hosts and provides no documented way to derive the correct one from
`api_server` alone). Check your console's API documentation page for the
exact regional token URL.

## Check it worked

Set `WORKSPACEONE_CLIENT_ID`, `WORKSPACEONE_CLIENT_SECRET`, `WORKSPACEONE_API_SERVER` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("workspaceone", record_limit=5)
print(ccm.collect("computers").head())
```

A table of rows means the credential works. See the [Workspace ONE collector page](../collectors/workspaceone.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/workspaceone.md). |
