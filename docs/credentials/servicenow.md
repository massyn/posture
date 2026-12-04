# ServiceNow credential setup

[Back to the ServiceNow collector page](../collectors/servicenow.md)

These steps create a dedicated service account with read-only access for the
CCM integration, using ServiceNow basic auth. The collector also supports an
OAuth2 resource-owner password grant (`auth_type=oauth2`, the default) if
your instance requires it instead. Talk to your ServiceNow admin about
which mode your instance expects. The role assignment below applies either
way.

## Create the service account

* Log in to your ServiceNow instance as an administrator.
* Navigate to **User Administration** > **Users**.
* Select **New**.
* Fill in the following fields:
    * **User ID**: `ccm_readonly`
    * **First name**: `CCM`
    * **Last name**: `Read Only`
    * **Email**: enter an appropriate service account email address
    * **Password**: generate a strong password and store it securely
* Tick **Web service access only** to prevent interactive logins.
* Select **Submit**.

## Assign roles

* Open the user record you just created.
* Scroll to the **Roles** related list at the bottom of the form.
* Select **Edit**.
* Search for and add the following roles:
    * `DATA_READER`
    * `sn_vul.vulnerability_read`
* Select **Save**.

## Record the credentials

Store the following values securely. These map directly to the collector's
required config:

| Value | Config key | Environment variable |
| --- | --- | --- |
| Instance name (e.g. `yourinstance` for `https://yourinstance.service-now.com`) | `instance` | `SERVICENOW_INSTANCE` |
| User ID | `username` | `SERVICENOW_USERNAME` |
| Password | `password` | `SERVICENOW_PASSWORD` |

If your instance requires the OAuth2 flow instead of basic auth, set
`auth_type=oauth2` and provide `client_id`/`client_secret` in addition to
`username`/`password` (`SERVICENOW_AUTH_TYPE`, `SERVICENOW_CLIENT_ID`,
`SERVICENOW_CLIENT_SECRET`). Your ServiceNow admin provisions the OAuth
application registration separately from the service account above.

## Check it worked

Set `SERVICENOW_INSTANCE` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("servicenow", record_limit=5)
print(ccm.collect("cmdb_ci").head())
```

A table of rows means the credential works. See the [ServiceNow collector page](../collectors/servicenow.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/servicenow.md). |
