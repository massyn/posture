# CrowdStrike Falcon Cloud Security (CSPM) credential setup

[Back to the CrowdStrike Falcon Cloud Security collector page](../collectors/crowdstrike_cspm.md)

These steps create a dedicated API client with read-only CSPM scopes for the
CCM integration. This is a distinct product surface from Falcon endpoint
protection (see [CrowdStrike](crowdstrike.md)). It needs its own API client
and its own credentials, even against the same Falcon tenant.

## Create the API client

* Sign in to your CrowdStrike Falcon instance as an administrator.
* Expand the side menu and select **Support and resources**.
* Under **Resources and tools**, select **API clients and keys**.
* Select **Create API client**.
* Fill in the following field:
    * **Client Name**: `CCM - Read Only`
* Under **Scope**, enable the following permission to **Read**:
    * CSPM Registration
* Select **Create**.

## Record the credentials

Store the following values securely. These map directly to the collector's
required config:

| Value | Config key | Environment variable |
| --- | --- | --- |
| Client ID | `client_id` | `CROWDSTRIKE_CSPM_CLIENT_ID` |
| Client Secret | `client_secret` | `CROWDSTRIKE_CSPM_CLIENT_SECRET` |

The collector auto-discovers your CrowdStrike cloud region from the token
response, the same as [CrowdStrike](crowdstrike.md), so there is no base URL to
configure.

## Check it worked

Set `CROWDSTRIKE_CSPM_CLIENT_ID`, `CROWDSTRIKE_CSPM_CLIENT_SECRET` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("crowdstrike_cspm", record_limit=5)
print(ccm.collect("cloud_asset_inventory").head())
```

A table of rows means the credential works. See the [Crowdstrike Falcon Cloud Security (CSPM) collector page](../collectors/crowdstrike_cspm.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/crowdstrike_cspm.md). |
