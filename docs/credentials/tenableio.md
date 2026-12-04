# Tenable.io credential setup

[Back to the Tenable.io collector page](../collectors/tenableio.md)

Tenable.io API keys are generated per-user and inherit that user's own
role. There is no separate scoped-token concept. These steps create a
dedicated user with Tenable.io's **Basic** role (read-only) so the
resulting keys carry the minimum access available, rather than reusing a
personal admin account.

## Create the user account

* Log in to Tenable.io (`cloud.tenable.com`) as an administrator.
* Navigate to **Settings** > **Access Control** > **Users**, and create a
  new user (e.g. `ccm-readonly@yourdomain.com`).
* Assign the **Basic** role, Tenable.io's lowest-privilege role, which is read-only
  across scans/assets/vulnerabilities.

## Generate the API keys

* Sign in to Tenable.io **as that user** (API keys are generated per-account
  from **My Account**, not centrally by an admin on the user's behalf).
* Select the user profile icon (top right) to open **My Account**.
* In the left navigation, select **API Keys**.
* Select **Generate** in the bottom-left corner, and confirm. This
  invalidates any existing keys for the account (only one active key pair
  per user at a time).
* Copy the **Access Key** and **Secret Key** immediately. Tenable.io only
  displays them once, and they cannot be retrieved again after leaving the
  page.

## Record the credentials

Store the following values securely. These map directly to the collector's
required config:

| Value | Config key | Environment variable |
| --- | --- | --- |
| Access Key | `access_key` | `TENABLEIO_ACCESS_KEY` |
| Secret Key | `secret_key` | `TENABLEIO_SECRET_KEY` |

## Check it worked

Set `TENABLEIO_ACCESS_KEY`, `TENABLEIO_SECRET_KEY` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("tenableio", record_limit=5)
print(ccm.collect("assets").head())
```

A table of rows means the credential works. See the [Tenable.io collector page](../collectors/tenableio.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/tenableio.md). |
