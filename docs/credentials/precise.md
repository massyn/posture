# Precise credential setup

[Back to the Precise collector page](../collectors/precise.md)

Precise (precise.io) has no public API documentation we could find, so
unlike the other `docs/credentials/*.md` pages, this one can't walk through
console navigation steps to provision the token. It covers only the two values the
collector actually needs and where they came from.

## What's needed

* **API token**: a bearer token for `Authorization: Bearer <token>`.
  Obtain it from whoever administers your organisation's Precise instance;
  it was previously issued directly rather than self-served through a
  documented console flow.
* **Instance**: the tenant identifier embedded in Precise's API URL
  (`https://api.precise.io/v1/<instance>/profiles`), e.g. `mantelgroup`.
  This is your organisation's Precise instance name, not a secret.

## Record the credentials

Store the following values securely. These map directly to the collector's
required config:

| Value | Config key | Environment variable |
| --- | --- | --- |
| API token | `token` | `PRECISE_TOKEN` |
| Instance identifier | `instance` | `PRECISE_INSTANCE` |

## Check it worked

Set `PRECISE_TOKEN`, `PRECISE_INSTANCE` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("precise", record_limit=5)
print(ccm.collect("profiles").head())
```

A table of rows means the credential works. See the [Precise collector page](../collectors/precise.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/precise.md). |
