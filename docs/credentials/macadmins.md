# MacAdmins SOFA Feed credential setup

[Back to the MacAdmins collector page](../collectors/macadmins.md)

No credentials are needed. The SOFA (Simple Organised Feed for Apple Software
Updates) feed maintained by the MacAdmins Open and Free Software project is
free and unauthenticated. There is nothing to provision in a vendor console.

## Record the credentials

Nothing to record. `CCM("macadmins")` needs no config and no environment
variables to run.

## Check it worked

Set the source's settings in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("macadmins", record_limit=5)
print(ccm.collect("macos_releases").head())
```

A table of rows means the credential works. See the [MacAdmins SOFA Feed collector page](../collectors/macadmins.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/macadmins.md). |
