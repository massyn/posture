# UpGuard credential setup

[Back to the UpGuard collector page](../collectors/upguard.md)

UpGuard issues exactly one API key/secret pair per account, tied to
whichever account enables API access. There is no separate scoped
service-account or read-only role for API keys. Provision this under a
dedicated account with the narrowest UpGuard user role your plan supports
(rather than a personal admin login) if your organisation has multiple
UpGuard seats; on single-seat accounts, the account owner's own key is the
only option.

## Enable API access and generate the key

* Log in to UpGuard.
* Select your account name (top right), then select **Manage…**.
* Enable **API Access**. This generates a **Service API Key** and
  **Secret Key** the first time it's turned on. Only one secret key exists
  per account; re-enabling does not rotate it.
* Copy both values and store them securely.

## Record the credentials

UpGuard's own API expects the Authorization header formed as
`Token token="<Service API Key><Secret Key>"` (the two values concatenated,
no separator). This collector's `api_key` config holds that complete
header value, not only the bare key.

| Value | Config key | Environment variable |
| --- | --- | --- |
| `Token token="<Service API Key><Secret Key>"` (concatenated) | `api_key` | `UPGUARD_API_KEY` |

`base_url` (`UPGUARD_BASE_URL`) is optional. Only set it if your account
is provisioned on a non-default UpGuard API host.

**Caveat:** UpGuard's API key is account-wide. There is no documented
mechanism to scope it to read-only access. Treat it as full-access and
restrict which account it's generated under accordingly.

## Check it worked

Set `UPGUARD_API_KEY` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("upguard", record_limit=5)
print(ccm.collect("breached_identities").head())
```

A table of rows means the credential works. See the [UpGuard collector page](../collectors/upguard.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/upguard.md). |
