# Salesforce credential setup

[Back to the Salesforce collector page](../collectors/salesforce.md)

Auth here is username + password + security token, the credentials a
Salesforce admin issues directly to a user, not a connected app (no
consumer key/secret needed). These steps create a dedicated integration
user on a minimal, read-only profile rather than reusing a personal login.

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

## Reset the security token

* Sign in to Salesforce **as the integration user**.
* Navigate to the user's personal settings and select **Reset My Security
  Token** (under **My Personal Information**, or search "Reset Security
  Token" in Setup's Quick Find if using Salesforce's newer Setup UI).
* Salesforce emails the new token to the user's registered email address.
  Copy it from there.

## Record the credentials

Store the following values securely. These map directly to the collector's
required config:

| Value | Config key | Environment variable |
| --- | --- | --- |
| Username | `username` | `SALESFORCE_USERNAME` |
| Password | `password` | `SALESFORCE_PASSWORD` |
| Security Token | `token` | `SALESFORCE_TOKEN` |

`domain` (`SALESFORCE_DOMAIN`) is optional. Set it if the org logs in
through a custom "My Domain" host rather than Salesforce's default login
host.

**Caveat:** if the integration user's login is IP-restricted (login IP
ranges on the profile), the **Reset My Security Token** option may not
appear. Either add the collector's outbound IP to the profile's allowed
ranges, or remove IP restrictions for this specific integration user, per
your org's security policy.

## Check it worked

Set `SALESFORCE_USERNAME`, `SALESFORCE_PASSWORD`, `SALESFORCE_TOKEN` in your environment or `.env`, then pull a few records:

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
