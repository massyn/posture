# Mailgun credential setup

[Back to the Mailgun collector page](../collectors/mailgun.md)

This page is for whoever owns the Mailgun account and needs to give posture an API key.

!!! warning
    Mailgun has no read-only API key. The primary account API key can also send mail and
    change domains.

Mailgun's [authentication documentation](https://documentation.mailgun.com/docs/mailgun/api-reference/authentication/)
describes two key types:

| Key | Allows |
| --- | --- |
| Primary account API key | All create, read, update and delete operations on every sending domain |
| Domain sending key | Sending messages through one domain only |

A domain sending key cannot read settings, so posture needs the primary account API
key. Treat it as a high-value secret: keep it in a secret store, never in a repository,
and replace it on a schedule.

Mailgun's API also reports other key kinds and roles on an account (`user`, `domain`,
`public` and `web`, with roles `admin` and `sending`). The documentation does not
describe them. Posture was verified with the primary key only.

## Find the primary account API key

Steps checked against Mailgun's
[authentication documentation](https://documentation.mailgun.com/docs/mailgun/api-reference/authentication/)
on 2026-12-05.

1. Sign in to the [Mailgun dashboard](https://app.mailgun.com/app/dashboard).
2. Open **Account Settings**, on the right-hand side.
3. Select **API Keys**.
4. Click the eye icon next to **Private API key** and copy the value.

Mailgun's documentation does not say how to rotate or delete a key. Check the **API Keys**
page for the options it offers.

## Pick the region

Mailgun serves each domain from the US or the EU. Set `region` to `eu` for an EU
account. It defaults to `us`. A key can be accepted by both regions, so a successful
login does not tell you which one holds your domains.

| Region | API host |
| --- | --- |
| `us` (default) | `api.mailgun.net` |
| `eu` | `api.eu.mailgun.net` |

Mailgun's authentication page does not list these hosts. They are the hosts posture
uses, set in the collector code, and were confirmed against a live account.

## Record the credentials

| Value | Config key | Environment variable |
| --- | --- | --- |
| Private API key | `api_key` | `MAILGUN_API_KEY` |
| Region, `us` or `eu` (optional) | `region` | `MAILGUN_REGION` |

## What posture reads

Posture only sends read requests. With the primary key it reads domains and their
settings, tracking settings, DKIM keys, the API key inventory, account users and
sending IPs. See the [Mailgun collector page](../collectors/mailgun.md) for the tables.

## Check it worked

Set `MAILGUN_API_KEY` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("mailgun", record_limit=5)
print(ccm.collect("domains").head())
```

A table of rows means the credential works.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The key is wrong or was replaced. | Copy the **Private API key** again and compare it with the environment variable. |
| A permission denied error (HTTP 403) | The key authenticates but cannot read this table, for example a domain sending key. | Use the primary account API key. |
| No domains returned | The account is in the other region. | Set `MAILGUN_REGION` to `eu`, or back to `us`. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/mailgun.md). |
