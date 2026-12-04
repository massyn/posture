# Drata credential setup

[Back to the Drata collector page](../collectors/drata.md)

Drata API keys are account-scoped bearer tokens with no independent
read/write split. The key inherits whatever the generating account can
see. Generate it from a dedicated read-only-equivalent account rather than
a personal admin's.

## Generate the API key

* Log in to Drata as the account the integration should run as.
* Navigate to **Settings** > **Developers** (or the account's API settings
  page).
* Select **Generate API Key**, name it `CCM`, and copy the value
  immediately. It is only shown once.

## Record the credentials

Store the following value securely. It maps directly to the collector's
required config:

| Value | Config key | Environment variable |
| --- | --- | --- |
| API Key | `api_key` | `DRATA_API_KEY` |

`endpoint` (`DRATA_ENDPOINT`) is optional. Set it only if Drata has given
your account a region-specific API host instead of the default.

**Caveat:** Drata has no scoped/read-only API key option. The key is
full-access to whatever the generating account can reach, so least
privilege here means choosing which account generates it, not a permission
you configure on the key itself.

## Check it worked

Set `DRATA_API_KEY` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("drata", record_limit=5)
print(ccm.collect("assets").head())
```

A table of rows means the credential works. See the [Drata collector page](../collectors/drata.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/drata.md). |
