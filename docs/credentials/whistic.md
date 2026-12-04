# Whistic credential setup

[Back to the Whistic collector page](../collectors/whistic.md)

These steps create a Whistic Public API key for the CCM integration. API
key generation requires Whistic Admin privileges; Whistic does not document
a lower-privilege or read-only role for API key issuance, so this must be
done by (or delegated to) an existing Whistic Admin (see the caveat below).

## Generate the API key

* Log in to Whistic as an Admin.
* Select **Settings** in the top navigation, then select **Integrations**.
* Find the **Whistic Public API** tile and select **Configure**.
* Select **Generate New Key**.
* Enter a label of `CCM - Read Only`.
* Whistic generates and displays the key. Copy it immediately and store it
  securely (Whistic keys do not expire, so treat this as a long-lived
  secret).

## Record the credentials

Store the following value securely. It maps directly to the collector's
required config:

| Value | Config key | Environment variable |
| --- | --- | --- |
| API Key | `token` | `WHISTIC_TOKEN` |

`endpoint` (`WHISTIC_ENDPOINT`) is optional. It defaults to Whistic's
public API host (`https://public.whistic.com/api`).

**Caveat:** Whistic's own documentation does not describe a read-only key
type or scoped permission model for Public API keys. A generated key
carries whatever access the Whistic Public API exposes to Admins as a
whole, not a narrower read-only grant. This collector (`vendors`,
`vendor_details`) only performs `GET` requests, but the key itself is not
restricted from Whistic's write endpoints at the platform level.

## Check it worked

Set `WHISTIC_TOKEN` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("whistic", record_limit=5)
print(ccm.collect("assessments").head())
```

A table of rows means the credential works. See the [Whistic collector page](../collectors/whistic.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/whistic.md). |
