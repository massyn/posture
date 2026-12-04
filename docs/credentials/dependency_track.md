# OWASP Dependency-Track: credential setup

[Back to the OWASP Dependency-Track collector page](../collectors/dependency_track.md)

These steps create a dedicated, read-only team and API key for the CCM
integration. Dependency-Track API keys belong to a team and carry exactly
that team's permissions, so the key is only as privileged as the team you
create for it.

## Create the read-only team

* Log in to Dependency-Track as an administrator.
* Go to **Administration** > **Access Management** > **Teams**.
* Select **Create Team** and name it `CCM - Read Only`.
* Open the new team and add only these permissions:
  * `VIEW_PORTFOLIO` for projects and their components
  * `VIEW_VULNERABILITY` for project findings
* If **Portfolio Access Control** is enabled on your server
  (**Administration** > **Configuration** > **Access**), also assign the
  projects the team may see. Projects not assigned to the team are left out
  of the collection without any error.

## Generate the API key

* In the same team view, under **API Keys**, select **+** to generate a key.
* Copy the key value. Newer servers show it in full only once.

Note the API server's base URL: the host that serves `/api/v1`, which is
not always the same host as the web front end.

## Record the credentials

Store the following values securely: they map directly to the collector's
config:

| Value | Config key | Environment variable |
| --- | --- | --- |
| Team API key | `api_key` | `DEPENDENCY_TRACK_API_KEY` |
| API server base URL (e.g. `https://dtrack-api.example.com`) | `endpoint` | `DEPENDENCY_TRACK_ENDPOINT` |

Give `endpoint` without the `/api/v1` suffix; the collector adds it.

## Check it worked

Set `DEPENDENCY_TRACK_API_KEY`, `DEPENDENCY_TRACK_ENDPOINT` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("dependency_track", record_limit=5)
print(ccm.collect("project_components").head())
```

A table of rows means the credential works. See the [OWASP Dependency-Track collector page](../collectors/dependency_track.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/dependency_track.md). |
