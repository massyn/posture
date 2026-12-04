# PhriendlyPhishing credential setup

[Back to the PhriendlyPhishing collector page](../collectors/phriendly_phishing.md)

These steps generate Reporting API credentials in the Phriendly Phishing
console. The Reporting API is inherently read-only (it has no write
endpoints), so there is no separate role/scope to restrict beyond
generating the credentials themselves. Note that Phriendly Phishing's
Reporting API data is only refreshed once per day (updated overnight), not
in real time.

## Generate the credentials

* Log in to your Phriendly Phishing platform as an administrator.
* Navigate to **Settings** > **Reporting API**.
* Generate the API credentials (client ID and client secret) from this
  page.
* Copy both values immediately. Phriendly Phishing does not store the
  secret for later display. If lost, use **Access Credentials** on the same
  page to have them re-sent, or regenerate.

**Caveat:** Phriendly Phishing's own admin console screens for this step
were not directly inspected. The steps above are drawn from Phriendly
Phishing's public support documentation, not a live walkthrough. Confirm
the exact navigation against a real tenant before relying on this doc, and
correct it if the console has moved.

## Record the credentials

Store the following values securely. These map directly to the collector's
required config:

| Value | Config key | Environment variable |
| --- | --- | --- |
| Client ID | `client_id` | `PHRIENDLY_PHISHING_CLIENT_ID` |
| Client secret | `client_secret` | `PHRIENDLY_PHISHING_CLIENT_SECRET` |

Access tokens issued from these credentials expire after 12 hours; the
collector re-authenticates automatically, no action needed on your part.

## Check it worked

Set `PHRIENDLY_PHISHING_CLIENT_ID`, `PHRIENDLY_PHISHING_CLIENT_SECRET` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("phriendly_phishing", record_limit=5)
print(ccm.collect("clicks").head())
```

A table of rows means the credential works. See the [PhriendlyPhishing collector page](../collectors/phriendly_phishing.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/phriendly_phishing.md). |
