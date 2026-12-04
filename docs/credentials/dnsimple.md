# DNSimple credential setup

[Back to the DNSimple collector page](../collectors/dnsimple.md)

These steps create an account-scoped API access token for the CCM
integration.

## Create the access token

* Log in to your DNSimple account.
* Navigate to your account page and select the **API & Access** tab.
* Under access tokens, select the option to add a new token.
* Choose an **Account** token (not a user token). An account token is
  scoped to the resources of this account only, rather than every account
  the creating user belongs to.
* Label it `CCM - Read Only`, generate it, and copy the value immediately.
  It is only shown once.

**If your plan includes scoped access tokens** (DNSimple's Teams plan and
higher): restrict the token to read-only access on domains/zones rather
than issuing an unscoped account token. This feature is not available on
every plan, so it may not be an option depending on your subscription.

## Record the credentials

Store the following value securely. It maps directly to the collector's
required config:

| Value | Config key | Environment variable |
| --- | --- | --- |
| Access Token | `token` | `DNSIMPLE_TOKEN` |

`endpoint` (`DNSIMPLE_ENDPOINT`) is optional. Set it only if you're
pointed at DNSimple's sandbox environment instead of production.

**Caveat:** whether your account has scoped (read-only) tokens available
depends on plan tier, so confirm current availability against your own
DNSimple account before assuming a read-only token is possible; otherwise
the account token above is full-access by default and should be treated
accordingly.

## Check it worked

Set `DNSIMPLE_TOKEN` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("dnsimple", record_limit=5)
print(ccm.collect("domains").head())
```

A table of rows means the credential works. See the [DNSimple collector page](../collectors/dnsimple.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/dnsimple.md). |
