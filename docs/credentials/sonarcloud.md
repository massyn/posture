# SonarCloud credential setup

[Back to the SonarCloud collector page](../collectors/sonarcloud.md)

SonarCloud tokens inherit whatever permissions the account that generated
them has in the organisation. There is no separate, independently-scoped
API-client concept the way Snyk/AppOmni/UpGuard have. The read-only shape
here is: provision a dedicated user, give it the least-privileged role that
still exposes the resources this collector reads (`organizations`,
`projects`, `issues`, `hotspots`, `quality_gate_status`, `measures`), then
generate that user's token.

## Provision a dedicated read-only member

* As an organisation administrator, invite a new member to the
  organisation (**Organization** > **Members** > **Invite**), or use a
  service/bot account if your identity provider supports one.
* Name it consistently, e.g. `CCM - Read Only`, so it's recognisable in
  audit logs.
* Do **not** grant it the **Admin** organisation permission, and do not add
  it to any group with **Administer**, **Administer Security Hotspots**,
  or **Execute Analysis** permissions. Membership alone is enough to read
  project/issue/hotspot/quality-gate/measure data for every project the
  member has **Browse** access to. SonarCloud's default is that every
  organisation member can browse every public project without any extra
  grant. If your organisation uses private projects, either add the
  read-only member to a group with **Browse** permission on those
  projects, or grant it directly per-project (**Project** > **Permissions**
  > **Browse**).

## Generate the token

* Log in as the read-only member (or, for a bot account, however your
  identity provider surfaces its session).
* Go to **My Account** > **Security**.
* Under **Generate Tokens**, enter a name (e.g. `ccm-read-only`), leave the
  type as a User Token, and select an expiry appropriate for your
  operational process (SonarCloud tokens can be set to never expire, but a
  rotation policy is recommended).
* Click **Generate** and copy the token immediately. SonarCloud shows it
  only once.

## Find the organisation key

* The organisation key is shown in the URL when browsing the organisation
  (`https://sonarcloud.io/organizations/<key>/...`) and on
  **Organization** > **Administration** > **General Settings**.

## Record the credentials

| Value | Config key | Environment variable |
| --- | --- | --- |
| User token | `token` | `SONARCLOUD_TOKEN` |
| Organisation key | `organization` | `SONARCLOUD_ORGANIZATION` |

## Check it worked

Set `SONARCLOUD_TOKEN`, `SONARCLOUD_ORGANIZATION` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("sonarcloud", record_limit=5)
print(ccm.collect("hotspots").head())
```

A table of rows means the credential works. See the [SonarCloud collector page](../collectors/sonarcloud.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/sonarcloud.md). |
