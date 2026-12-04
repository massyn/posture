# HCL BigFix credential setup

[Back to the HCL BigFix collector page](../collectors/bigfix.md)

These steps create a dedicated, non-master console operator for the CCM
integration. BigFix has no read-only API key: the collector authenticates
over HTTP Basic as a console operator, and every query it runs returns only
what that operator can see. Restricting the operator's *permissions* keeps it
read-only; giving it full *visibility* keeps the snapshot complete.

**Unverified:** these steps follow HCL's public BigFix Platform
documentation and have not been checked against a live console. Menu labels
vary between BigFix versions, so verify each step on your own deployment.

## Create the operator

* Log in to the BigFix Console as a Master Operator.
* Go to **BigFix Management** > **Operators**.
* Right-click in the operator list and select **Create Local Operator**
  (or **Add LDAP Operator** to use a directory service account instead).
* Name it `CCM - Read Only` and set a strong password.
* On the operator's **Details** tab, set:
  * **Master Operator**: No
  * **Can use REST API**: Yes
  * **Can Create Actions**: No
  * **Custom Content**: No
  * **Can Lock**: No
  * **Can Submit Queries**: No
* On the **Administered Computers** tab (or via a **Role**), grant visibility
  of every computer the collection should cover (typically all computers).
  An operator scoped to a subset produces a snapshot of that subset only,
  with no error to say so.
* On the **Sites** tab, grant **Reader** access to every site whose Fixlets
  should appear in `fixlets` and `fixlet_results` (e.g. the patch and
  Enterprise Security sites).
* Save the changes.

## Prerequisites on the server

* `/api/query` evaluates Session Relevance through BigFix Explorer when one
  is deployed, otherwise through Web Reports. At least one must be running.
* Note the root server's REST API base URL, including the port (default
  `52311`), e.g. `https://bigfix.example.com:52311`.
* If the root server presents a certificate signed by an internal CA, export
  that CA (and any intermediates) as a PEM bundle for `ca_bundle` below.
  If it presents a self-signed certificate you cannot obtain a CA for,
  `insecure` disables certificate verification altogether. This exposes the
  operator's password to anyone able to intercept the connection, so prefer
  `ca_bundle` wherever possible.

## Record the credentials

Store the following values securely. They map directly to the collector's
config:

| Value | Config key | Environment variable |
| --- | --- | --- |
| Root server base URL (with port) | `endpoint` | `BIGFIX_ENDPOINT` |
| Operator name | `username` | `BIGFIX_USERNAME` |
| Operator password | `password` | `BIGFIX_PASSWORD` |
| Path to a PEM CA bundle (optional) | `ca_bundle` | `BIGFIX_CA_BUNDLE` |
| Disable certificate verification (optional, `true`/`false`) | `insecure` | `BIGFIX_INSECURE` |

`ca_bundle` and `insecure` are mutually exclusive. With neither set, the
server's certificate is verified against the system's default trust store.

## Check it worked

Set `BIGFIX_ENDPOINT`, `BIGFIX_USERNAME`, `BIGFIX_PASSWORD` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("bigfix", record_limit=5)
print(ccm.collect("computers").head())
```

A table of rows means the credential works. See the [HCL BigFix collector page](../collectors/bigfix.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/bigfix.md). |
