# SecurityScorecard credential setup

[Back to the SecurityScorecard collector page](../collectors/securityscorecard.md)

SecurityScorecard API tokens are account-scoped with no independent
read/write split. The token inherits whatever the generating account can
see. Generate it from a dedicated account rather than a personal admin's.

## Generate the API token

* Log in to the SecurityScorecard platform as the account the integration
  should run as.
* Navigate to **Settings** > **API Access** (or the account's API token
  page).
* Generate a new token and copy the value immediately. It is only shown
  once.

## Record the credentials

Store the following value securely. It maps directly to the collector's
required config:

| Value | Config key | Environment variable |
| --- | --- | --- |
| API Token | `token` | `SECURITYSCORECARD_TOKEN` |

**Caveat:** SecurityScorecard has no scoped/read-only token option. The
token is full-access to whatever the generating account can reach, so
least privilege here means choosing which account generates it, not a
permission you configure on the token itself.

## Check it worked

Set `SECURITYSCORECARD_TOKEN` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("securityscorecard", record_limit=5)
print(ccm.collect("company_factors").head())
```

A table of rows means the credential works. See the [SecurityScorecard collector page](../collectors/securityscorecard.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/securityscorecard.md). |
