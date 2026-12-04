# Microsoft Teams credential setup

[Back to the Microsoft Teams collector page](../collectors/teams.md)

These steps create an Entra ID app registration with read-only access to
Teams, channels, and team governance settings. Auth is shared plumbing
(`posture.collectors._azure_oauth`) with [Intune](intune.md),
[MDE](mde.md), and [Entra ID](azure_entra.md). The same app registration
can serve all four collectors if you'd rather provision one
`CCM - Read Only` identity for all of Azure AD client-credentials auth
rather than one per collector; grant it the union of every collector's
permission table and reuse the same tenant ID/client ID/client secret for
each.

## Create the app registration

* Sign in to the [Entra admin centre](https://entra.microsoft.com) as a
  Global Administrator or Application Administrator.
* Navigate to **Identity** > **Applications** > **App registrations**.
* Select **New registration**.
* Fill in the following fields:
    * **Name**: `CCM - Read Only`
    * **Supported account types**: Accounts in this organisational directory
      only (single tenant)
    * **Redirect URI**: leave blank
* Select **Register**.
* Note the **Application (client) ID** and **Directory (tenant) ID** from the
  Overview page.

## Create a client secret

* In the app registration, navigate to **Certificates and secrets**.
* Select **New client secret**.
* Set a **Description** of `CCM` and choose an appropriate expiry period.
* Select **Add**.
* Copy the secret **Value** immediately. It is only shown once.

## Add API permissions

Navigate to **API permissions** and add the following **Application**
permissions (not Delegated) under **Microsoft Graph**:

| Permission | Purpose |
| --- | --- |
| `Group.Read.All` | `teams` (teams are listed via the groups endpoint, filtered to Team-provisioned groups) |
| `TeamSettings.Read.All` | `team_settings` |
| `ChannelSettings.Read.All` | `channels` |
| `TeamsAppInstallation.Read.All` | `installed_apps` |
| `TeamMember.Read.All` | `team_members` |
| `Reports.Read.All` | `user_activity` |

After adding permissions, select **Grant admin consent** and confirm.

`user_activity` pulls Microsoft's usage report data, which is de-identified
(hashed user IDs/UPNs) by default. To get real user principal names in this
resource, an admin must turn off **Display concealed names in all reports**
under **Settings** > **Org settings** > **Reports** in the [Microsoft 365
admin centre](https://admin.microsoft.com).

## Record the credentials

Store the following values securely. These map directly to the collector's
required config:

| Value | Config key | Environment variable |
| --- | --- | --- |
| Directory (tenant) ID | `tenant_id` | `TEAMS_TENANT_ID` |
| Application (client) ID | `client_id` | `TEAMS_CLIENT_ID` |
| Client secret | `client_secret` | `TEAMS_CLIENT_SECRET` |

## Check it worked

Set `TEAMS_TENANT_ID`, `TEAMS_CLIENT_ID`, `TEAMS_CLIENT_SECRET` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("teams", record_limit=5)
print(ccm.collect("channels").head())
```

A table of rows means the credential works. See the [Microsoft Teams collector page](../collectors/teams.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/teams.md). |
