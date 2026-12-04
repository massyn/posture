# Recorded Future credential setup

[Back to the Recorded Future collector page](../collectors/recorded_future.md)

Recorded Future API tokens are generated per-user and inherit that user's
own module entitlements. They are not independently scoped. Generate the
token from a dedicated integration user with only the modules this
collector needs (Alerts, Vulnerability Intelligence) enabled, rather than a
personal analyst or admin account.

## Generate the API token

* You must be an Enterprise Administrator, or have an Enterprise
  Administrator generate this on your behalf.
* Log in to the Recorded Future portal as the account the token should be
  scoped to.
* Navigate to the account/API settings page and create a new API token.
* Copy the token value immediately. It is only shown once.

## Record the credentials

Store the following value securely. It maps directly to the collector's
required config:

| Value | Config key | Environment variable |
| --- | --- | --- |
| API Token | `token` | `RECORDEDFUTURE_TOKEN` |

**Caveat:** Recorded Future has no read-only token flag. The token carries
whatever module/API entitlements the generating account has. Least privilege
here means provisioning a dedicated integration user with only the Alerts
and Vulnerability Intelligence modules licensed, not a token permission
configured at generation time.

## Check it worked

Set `RECORDEDFUTURE_TOKEN` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("recorded_future", record_limit=5)
print(ccm.collect("alerts").head())
```

A table of rows means the credential works. See the [Recorded Future collector page](../collectors/recorded_future.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/recorded_future.md). |
