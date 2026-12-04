# Cisco Duo credential setup

[Back to the Cisco Duo collector page](../collectors/duo.md)

These steps create a dedicated Duo Admin API application scoped to
read-only access, rather than reusing an existing integration's keys.

## Create the Admin API application

* Sign in to the [Duo Admin Panel](https://admin.duosecurity.com) as an
  administrator with the **Grant applications** permission.
* Navigate to **Applications** > **Protect an Application**.
* Search for **Admin API** and select **Protect**.
* Name it `CCM - Read Only`.

## Grant read-only permissions

* On the application's settings page, under **Permissions**, select only
  **Grant read resource**. This is the minimum needed for the collector's
  `users`/`groups`/`endpoints`/`phones`/`tokens` resources. Do not grant
  **Grant write resource** or **Grant admin**.
* Save the application.

## Record the credentials

Copy the following values from the application's settings page. These map
directly to the collector's required config:

| Value | Config key | Environment variable |
| --- | --- | --- |
| API hostname (e.g. `api-xxxxxxxx.duosecurity.com`) | `api_hostname` | `DUO_API_HOSTNAME` |
| Integration key | `integration_key` | `DUO_INTEGRATION_KEY` |
| Secret key | `secret_key` | `DUO_SECRET_KEY` |

Store the secret key securely. Duo shows it only once, at creation time.

## Check it worked

Set `DUO_API_HOSTNAME`, `DUO_INTEGRATION_KEY`, `DUO_SECRET_KEY` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("duo", record_limit=5)
print(ccm.collect("admins").head())
```

A table of rows means the credential works. See the [Cisco Duo collector page](../collectors/duo.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/duo.md). |
