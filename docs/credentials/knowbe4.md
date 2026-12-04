# KnowBe4 credential setup

[Back to the KnowBe4 collector page](../collectors/knowbe4.md)

These steps generate a Reporting API token in the KnowBe4 console. The
Reporting API is inherently read-only (it has no write endpoints), so there
is no separate role/scope to restrict beyond enabling the API itself.

## Enable and generate the token

* Log in to your KnowBe4 console (KSAT) as an administrator.
* Select your email address in the top-right corner and select
  **Account Settings**.
* Navigate to **Account Integrations** > **API**.
* Under **Reporting API**, toggle **Enable Report API Access** on.
* Select **Reporting API** to open the Reporting API subtab.
* In the top-right corner, select **+ Create New API Token**.
* Enter a descriptive name, e.g. `CCM - Read Only`, and ensure **Status** is
  enabled.
* Select **Create Token**.
* Copy the token value immediately from the confirmation pop-up. It is not
  shown again after the window closes.

## Record the credentials

Store the following values securely. These map directly to the collector's
required config:

| Value | Config key | Environment variable |
| --- | --- | --- |
| Reporting API token | `token` | `KNOWBE4_TOKEN` |

### Optional

| Value | Config key | Environment variable |
| --- | --- | --- |
| Region (`us` or `eu`; defaults to `us`), and must match the region your KnowBe4 console is hosted in | `region` | `KNOWBE4_REGION` |

## Check it worked

Set `KNOWBE4_TOKEN` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("knowbe4", record_limit=5)
print(ccm.collect("pst_recipients").head())
```

A table of rows means the credential works. See the [KnowBe4 collector page](../collectors/knowbe4.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/knowbe4.md). |
