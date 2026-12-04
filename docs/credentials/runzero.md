# runZero credential setup

[Back to the runZero collector page](../collectors/runzero.md)

These steps create a dedicated, read-only export API key for the CCM
integration. runZero's Export API keys are export-only by design. They
carry no write capability regardless of the console user they're generated
under, but a dedicated key still keeps the credential's provenance clear for
audit.

## Create the export API key

* Log in to the runZero console.
* Select your organisation (or the specific org this key should be scoped
  to, as a token is scoped to one org's asset inventory).
* Go to **Organization Settings** > **API** (or **Account** > **API Keys**,
  depending on console version).
* Under **Export API Keys**, select **Create Export API Key**.
* Name it `CCM - Read Only`.
* Copy the key value immediately. It is only shown once.

If the runZero console is self-hosted (on-prem/private cloud) rather than
the SaaS console, note the console's own base URL, as it's needed for the
`endpoint` config below.

## Record the credentials

Store the following values securely. They map directly to the collector's
config:

| Value | Config key | Environment variable |
| --- | --- | --- |
| Export API Key | `token` | `RUNZERO_TOKEN` |
| Console base URL (optional; only if self-hosted) | `endpoint` | `RUNZERO_ENDPOINT` |

`endpoint` defaults to `https://console.runzero.com/api/v1.0` (the SaaS
console) when unset.

## Check it worked

Set `RUNZERO_TOKEN` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("runzero", record_limit=5)
print(ccm.collect("assets").head())
```

A table of rows means the credential works. See the [runZero collector page](../collectors/runzero.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/runzero.md). |
