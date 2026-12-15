# Salesforce credential setup

[Back to the Salesforce collector page](../collectors/salesforce.md)

Auth is the OAuth2 **client credentials** flow: a connected app's consumer key
and secret, with no user password or security token. The token acts as the
app's "Run As" user, so these steps create a dedicated read-only integration
user for it.

!!! warning "Upgrading from 1.x"
    2.0.0 removes username, password and security token login
    (`SALESFORCE_USERNAME`, `SALESFORCE_PASSWORD`, `SALESFORCE_TOKEN`).
    Salesforce is [retiring SOAP API `login()`](https://help.salesforce.com/s/articleView?id=005132110&type=1).

This org's collector reads five custom objects (see
`src/posture/collectors/salesforce.json`): `fixed_asset__c`,
`krow__location__c`, `krow__project_resources__c`, `domain__c`, and
`krow__team__c`. The profile/permission set below must grant **Read**
object- and field-level access to those objects specifically. Review the profile or
permission set each time a new object is added to that file.

## Create the integration user

* Log in to Salesforce as an administrator.
* Navigate to **Setup** > **Users** > **Users**, and select **New User**.
* Fill in the standard fields (name, username, email) for a dedicated
  service account (e.g. `ccm-readonly@yourorg.com`).
* Assign a minimal profile: start from **Minimum Access - Salesforce** (or
  **Minimum Access - API Only Integrations**, Salesforce's newer
  least-privilege profile built for API-only integration users) rather
  than a standard user profile.
* Ensure **API Enabled** is granted (required on the profile/permission set
  for any API access at all).

## Grant read access to the required objects

* Via a **Permission Set** (preferred over editing the base profile
  directly): create one named `CCM - Read Only`, grant **Read** object- and
  field-level access to `Fixed_Asset__c`, `krow__Location__c`,
  `krow__Project_Resources__c`, `Domain__c`, and `krow__Team__c`, and
  assign it to the integration user.
* Do not grant Create/Edit/Delete on any object. This integration is
  read-only.

## Create the connected app

* In **Setup**, create an **External Client App** (or a **Connected App** on
  orgs that still allow new ones) and enable OAuth.
* Enter a callback URL. The form requires one, but this flow never uses it.
* Select the **Manage user data via APIs (api)** OAuth scope.
* Enable the **Client Credentials Flow**, and under the app's policies set
  **Run As** to the integration user created above.
* Copy the **Consumer Key** and **Consumer Secret** from the app's OAuth
  settings.

## Record the credentials

Store the following values securely. These map directly to the collector's
required config:

| Value | Config key | Environment variable |
| --- | --- | --- |
| Consumer Key | `consumer_key` | `SALESFORCE_CONSUMER_KEY` |
| Consumer Secret | `consumer_secret` | `SALESFORCE_CONSUMER_SECRET` |
| My Domain name | `domain` | `SALESFORCE_DOMAIN` |

For `https://acme.my.salesforce.com` the domain is `acme`. `acme.my`, the full
host and the full URL also work. A sandbox is `acme--uat.sandbox`. `login` and
`test` are not accepted, because this flow needs the org's own host.

## Check it worked

Set `SALESFORCE_CONSUMER_KEY`, `SALESFORCE_CONSUMER_SECRET`, `SALESFORCE_DOMAIN` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("salesforce", record_limit=5)
print(ccm.collect("domain__c").head())
```

A table of rows means the credential works. See the [Salesforce collector page](../collectors/salesforce.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/salesforce.md). |
