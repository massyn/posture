# Jamf credential setup

[Back to the Jamf collector page](../collectors/jamf.md)

These steps create a dedicated API client with read-only access for the CCM
integration, using Jamf Pro's API Roles and Clients feature (Jamf Pro 10.35+).
This uses OAuth2 client credentials (client ID and secret), not a username
and password.

## Create the API role

* Log in to your Jamf Pro instance as an administrator.
* Navigate to **Settings** > **System** > **API Roles and Clients**.
* Select the **API Roles** tab and select **New**.
* Set the **Display Name** to `CCM - Read Only`.
* Under **Privileges**, enable the following **Read** permissions:
    * Computers
    * Computer Management
    * Computer Inventory Collection
    * Mobile Devices
    * Mobile Device Management
    * Policies
    * Configuration Profiles
    * macOS Configuration Profiles
    * Users
    * Buildings
    * Departments
    * Categories
* Select **Save**.

## Create the API client

* Select the **API Clients** tab and select **New**.
* Fill in the following fields:
    * **Display Name**: `CCM - Read Only`
    * **Enabled**: tick to enable
    * **Access Token Lifetime**: set to an appropriate value (e.g. 30 minutes)
* Under **API Roles**, add the `CCM - Read Only` role created above.
* Select **Save**.
* On the saved record, select **Generate Client Secret**.
* Copy the **Client ID** and **Client Secret** immediately. The secret is
  only shown once.

## Record the credentials

Store the following values securely. These map directly to the collector's
required config:

| Value | Config key | Environment variable |
| --- | --- | --- |
| Jamf Pro URL (e.g. `https://yourinstance.jamfcloud.com`) | `url` | `JAMF_URL` |
| Client ID | `client_id` | `JAMF_CLIENT_ID` |
| Client secret | `client_secret` | `JAMF_CLIENT_SECRET` |

## Check it worked

Set `JAMF_URL`, `JAMF_CLIENT_ID`, `JAMF_CLIENT_SECRET` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("jamf", record_limit=5)
print(ccm.collect("buildings").head())
```

A table of rows means the credential works. See the [Jamf collector page](../collectors/jamf.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/jamf.md). |
