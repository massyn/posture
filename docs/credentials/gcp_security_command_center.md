# GCP Security Command Center credential setup

[Back to the GCP Security Command Center collector page](../collectors/gcp_security_command_center.md)

These steps create a dedicated service account with the minimum
organisation-level role Security Command Center's read APIs need, rather
than reusing a broader project-owner service account.

## Create the service account

* Sign in to the [Google Cloud Console](https://console.cloud.google.com)
  as a user with **Organization Admin** or equivalent IAM-granting
  permissions.
* Navigate to **IAM & Admin** > **Service Accounts** in a project under the
  organisation you want to collect from.
* Select **Create Service Account**, name it `ccm-readonly`, and finish
  creation without granting project-level roles yet.

## Grant the read-only role at the organisation level

* Navigate to the organisation's **IAM & Admin** > **IAM** page (not the
  project's). Security Command Center findings/assets are
  organisation-scoped, so the role must be granted at the organisation,
  not the project.
* Select **Grant Access**, add the service account, and assign the
  **Security Center Assets Viewer** (`roles/securitycenter.assetsViewer`)
  and **Security Center Findings Viewer**
  (`roles/securitycenter.findingsViewer`) roles, both read-only.

## Create and download a key

* Back on the service account's page, navigate to the **Keys** tab.
* Select **Add Key** > **Create new key** > **JSON**.
* Download the resulting JSON file and store it securely. This is a
  long-lived credential; treat it like a password.

## Record the credentials

| Value | Config key | Environment variable |
| --- | --- | --- |
| Path to the downloaded service account JSON file | `service_account_json_path` | `GCP_SCC_SERVICE_ACCOUNT_JSON_PATH` |
| Organization ID (numeric, from **IAM & Admin** > **Settings** at the org level) | `organization_id` | `GCP_SCC_ORGANIZATION_ID` |

## Check it worked

Set `GCP_SCC_SERVICE_ACCOUNT_JSON_PATH`, `GCP_SCC_ORGANIZATION_ID` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("gcp_security_command_center", record_limit=5)
print(ccm.collect("assets").head())
```

A table of rows means the credential works. See the [GCP Security Command Center collector page](../collectors/gcp_security_command_center.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/gcp_security_command_center.md). |
