# Microsoft Defender for Cloud credential setup

[Back to the Microsoft Defender for Cloud collector page](../collectors/defender_for_cloud.md)

This collector authenticates against Azure Resource Manager (ARM), not
Microsoft Graph, so access is granted as an Azure RBAC role on the
subscription, not an API permission on the app registration. It is a
separate app registration from the Graph-based collectors ([Entra
ID](azure_entra.md), [Intune](intune.md), [MDE](mde.md)); it can't share
their app registration because it needs a different token scope.

## Create the app registration

* Sign in to the [Entra admin centre](https://entra.microsoft.com) as a
  Global Administrator or Application Administrator.
* Navigate to **Identity** > **Applications** > **App registrations**.
* Select **New registration**, name it `CCM - Read Only (Defender for
  Cloud)`, leave the redirect URI blank, and select **Register**.
* Note the **Application (client) ID** and **Directory (tenant) ID** from
  the Overview page.

## Create a client secret

* In the app registration, navigate to **Certificates and secrets**.
* Select **New client secret**, set a description of `CCM`, and choose an
  expiry period.
* Copy the secret **Value** immediately. It is only shown once.

## Grant the Security Reader role on the subscription

* Navigate to the target **Subscription** > **Access control (IAM)**.
* Select **Add** > **Add role assignment**.
* Choose the **Security Reader** built-in role, which gives read-only access to
  Defender for Cloud's alerts, assessments, and recommendations, with no
  write/remediate access.
* Assign it to the app registration (search for it by name under
  **Members**).

## Record the credentials

| Value | Config key | Environment variable |
| --- | --- | --- |
| Directory (tenant) ID | `tenant_id` | `DEFENDER_FOR_CLOUD_TENANT_ID` |
| Application (client) ID | `client_id` | `DEFENDER_FOR_CLOUD_CLIENT_ID` |
| Client secret | `client_secret` | `DEFENDER_FOR_CLOUD_CLIENT_SECRET` |
| Subscription ID | `subscription_id` | `DEFENDER_FOR_CLOUD_SUBSCRIPTION_ID` |

## Check it worked

Set `DEFENDER_FOR_CLOUD_TENANT_ID`, `DEFENDER_FOR_CLOUD_CLIENT_ID`, `DEFENDER_FOR_CLOUD_CLIENT_SECRET`, `DEFENDER_FOR_CLOUD_SUBSCRIPTION_ID` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("defender_for_cloud", record_limit=5)
print(ccm.collect("alerts").head())
```

A table of rows means the credential works. See the [Microsoft Defender for Cloud collector page](../collectors/defender_for_cloud.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/defender_for_cloud.md). |
