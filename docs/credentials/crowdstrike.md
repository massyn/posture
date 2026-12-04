# CrowdStrike credential setup

[Back to the CrowdStrike collector page](../collectors/crowdstrike.md)

These steps create a dedicated API client with read-only scopes for the CCM
integration.

## Create the API client

* Log in to your CrowdStrike Falcon user interface as an admin-level user.
* Select the Falcon menu, select **Support**, then select **API Clients and Keys**.
* Select **Add new API client**.
* In **CLIENT NAME**, enter `CCM - Read Only`.
* In **DESCRIPTION**, enter `CrowdStrike API Read-Only key for CCM`.
* Set these API scopes to **READ**:
    * Detections
    * Hosts
    * Host Groups
    * Prevention Policies
    * Sensor Update Policies
    * User Management
    * Vulnerabilities
* Select **Add**.

## Record the credentials

Store the following values securely. These map directly to the collector's
required config:

| Value | Config key | Environment variable |
| --- | --- | --- |
| Client ID | `client_id` | `CROWDSTRIKE_CLIENT_ID` |
| Secret | `client_secret` | `CROWDSTRIKE_CLIENT_SECRET` |

The collector auto-discovers your CrowdStrike cloud region (`us-1`/`us-2`/
`eu-1`/`us-gov-1`) from the token response, so there is no base URL to configure.

## Check it worked

Set `CROWDSTRIKE_CLIENT_ID`, `CROWDSTRIKE_CLIENT_SECRET` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("crowdstrike", record_limit=5)
print(ccm.collect("host_groups").head())
```

A table of rows means the credential works. See the [CrowdStrike collector page](../collectors/crowdstrike.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/crowdstrike.md). |
