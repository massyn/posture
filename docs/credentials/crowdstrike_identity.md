# CrowdStrike Falcon Identity Protection credential setup

[Back to the CrowdStrike Falcon Identity Protection collector page](../collectors/crowdstrike_identity.md)

Falcon Identity Protection (formerly Preempt) is a distinct product surface
from Falcon endpoint protection ([CrowdStrike](crowdstrike.md)) and Falcon
Cloud Security ([CrowdStrike CSPM](crowdstrike_cspm.md)). It needs its own
dedicated API client, even against the same Falcon tenant.

## Create the API client

* Sign in to your CrowdStrike Falcon instance as an administrator.
* Expand the side menu and select **Support and resources**.
* Under **Resources and tools**, select **API clients and keys**.
* Select **Create API client** (or **Add new API client**, depending on
  your Falcon console version).
* Fill in the following fields:
    * **Client Name**: `CCM - Read Only`
    * **Description**: `CrowdStrike Identity Protection API Read-Only key for CCM`
* Under **Scope**, enable **Read** for:
    * **Identity Protection Entities**: covers `entities`/
      `entity_risk_factors` (the GraphQL inventory/risk-factor resources)
    * **Alerts**: covers `detections` (identity-related alerts, pulled via
      the shared Falcon Alerts API v2, filtered to `product:'idp'`)
* Select **Create**.

## Record the credentials

Store the following values securely. These map directly to the collector's
required config:

| Value | Config key | Environment variable |
| --- | --- | --- |
| Client ID | `client_id` | `CROWDSTRIKE_IDENTITY_CLIENT_ID` |
| Client Secret | `client_secret` | `CROWDSTRIKE_IDENTITY_CLIENT_SECRET` |

The collector auto-discovers your CrowdStrike cloud region from the token
response, the same as [CrowdStrike](crowdstrike.md) and
[CrowdStrike CSPM](crowdstrike_cspm.md), so there is no base URL to configure.

## Check it worked

Set `CROWDSTRIKE_IDENTITY_CLIENT_ID`, `CROWDSTRIKE_IDENTITY_CLIENT_SECRET` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("crowdstrike_identity", record_limit=5)
print(ccm.collect("detections").head())
```

A table of rows means the credential works. See the [Crowdstrike Falcon Identity Protection collector page](../collectors/crowdstrike_identity.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/crowdstrike_identity.md). |
