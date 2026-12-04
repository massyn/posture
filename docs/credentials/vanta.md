# Vanta credential setup

[Back to the Vanta collector page](../collectors/vanta.md)

These steps create a dedicated "Manage Vanta" OAuth application scoped to
read-only access for the CCM integration, using Vanta's API OAuth2
client-credentials flow.

## Create the application

* Log in to your Vanta account as an Administrator.
* Navigate to the **Developer Console** (Settings > API, or
  `https://app.vanta.com/settings/api` depending on your Vanta plan).
* Select **Create new application** (or **Manage applications** > **New**).
* Fill in the following field:
    * **Name**: `CCM - Read Only`
* Choose **Manage Vanta** as the application type (this is the type that
  exposes the resource-scoped API used by this collector).
* Under **Scopes**, grant read access to the resources this collector
  needs. Prefer the narrowest resource-scoped read permissions Vanta's
  console offers (e.g. `vanta-api.controls:read`,
  `vanta-api.documents:read`, `vanta-api.frameworks:read`,
  `vanta-api.groups:read`, `vanta-api.integrations:read`,
  `vanta-api.monitored-computers:read`, `vanta-api.people:read`,
  `vanta-api.tests:read`, `vanta-api.vulnerabilities:read`) over the broad
  `vanta-api.all:read` scope, if your Vanta plan's console lists them
  individually. Fall back to `vanta-api.all:read` if it doesn't.
* Select **Create** (or **Save**).
* Copy the generated **Client ID** and **Client Secret** immediately.
  The secret is only shown once.

**Caveat:** exact console labels above (menu names, whether resource-scoped
read permissions are exposed individually vs. only as `vanta-api.all:read`)
were not confirmed against a live Vanta tenant. Vanta's UI varies somewhat
by plan/tier. Confirm the exact navigation and available scopes against
your own tenant before relying on this doc.

## Record the credentials

Store the following values securely. These map directly to the collector's
required config:

| Value | Config key | Environment variable |
| --- | --- | --- |
| Client ID | `client_id` | `VANTA_CLIENT_ID` |
| Client Secret | `client_secret` | `VANTA_CLIENT_SECRET` |

## Check it worked

Set `VANTA_CLIENT_ID`, `VANTA_CLIENT_SECRET` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("vanta", record_limit=5)
print(ccm.collect("controls").head())
```

A table of rows means the credential works. See the [Vanta collector page](../collectors/vanta.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/vanta.md). |
