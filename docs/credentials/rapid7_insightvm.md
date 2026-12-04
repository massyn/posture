# Rapid7 InsightVM credential setup

[Back to the Rapid7 InsightVM collector page](../collectors/rapid7_insightvm.md)

This collector uses the Insight platform API key (not the on-premise
InsightVM console's Security Console API). It is a static key with no
independent read-only scope, so generate it from a dedicated Insight
platform user rather than a personal admin's.

## Generate the API key

* Sign in to the [Insight platform](https://insight.rapid7.com) as the
  user the integration should run as.
* Navigate to the user's account settings (avatar menu) > **API Keys**.
* Select **New API Key**, name it `CCM - Read Only`, and copy the value
  immediately. It is only shown once.

## Identify your region

Your Insight platform region determines the API host. It's visible in the
URL when you're signed in (e.g. `https://us.api.insight.rapid7.com` means `us`).
Valid values: `us`, `us2`, `us3`, `eu`, `ca`, `au`, `ap`.

## Record the credentials

| Value | Config key | Environment variable |
| --- | --- | --- |
| API Key | `api_key` | `RAPID7_INSIGHTVM_API_KEY` |
| Region | `region` | `RAPID7_INSIGHTVM_REGION` |

`region` is optional (defaults to `us`); `endpoint`
(`RAPID7_INSIGHTVM_ENDPOINT`) is an optional override if you need to point
at a host other than the standard `https://<region>.api.insight.rapid7.com`.

**Caveat:** the Insight platform API key has no read-only flag. It is
full-access to whatever the generating user can reach, so least privilege
here means provisioning a dedicated user with only vulnerability-management
read access, not a key permission configured at generation time.

## Check it worked

Set `RAPID7_INSIGHTVM_API_KEY` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("rapid7_insightvm", record_limit=5)
print(ccm.collect("assets").head())
```

A table of rows means the credential works. See the [Rapid7 InsightVM collector page](../collectors/rapid7_insightvm.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/rapid7_insightvm.md). |
