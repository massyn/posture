# Docker Hub credential setup

[Back to the Docker Hub collector page](../collectors/docker.md)

Docker Hub access for posture is a Docker ID (username) plus a **personal
access token** (PAT). Posture exchanges the two at
`POST https://hub.docker.com/v2/auth/token` for a short-lived session token and
sends that as a bearer token.

A PAT has one repository permission level, and it applies to every
repository the account can reach. A token cannot be limited to a single
repository.

| Permission | Allows |
| --- | --- |
| Repo Public Read-only (default) | View, search and pull public repositories |
| Repo Read-only | The above, plus private repositories the account has access to |
| Repo Read & Write | Read-only, plus pushing images |
| Repo Read, Write, Delete | Read & Write, plus deleting images and managing repositories |

Use **Repo Read-only**. It is the lowest level that lets posture see private
repositories, and it cannot push or delete if the token leaks. The default
(Public Read-only) works, but then posture only sees public repositories, so
`is_private` would never be true.

## Create the read-only personal access token

Steps checked against Docker's documentation on 2026-12-05.

1. Sign in to [Docker Home](https://app.docker.com/). Your email address must
   be verified before you can create a token.
2. Select your avatar in the top-right corner, then **Account settings**.
3. Select **Personal access tokens**, then **Generate new token**.
4. Enter a description such as `posture - read only`.
5. Choose an expiration date. The default is no expiry. Docker offers 30 days,
   90 days or a custom date up to one year away, and an expiry cannot be edited
   afterwards.
6. Under **Access permissions**, choose **Repo Read-only**. Leave Cloud
   Sandboxes access off.
7. Select **Generate** and copy the token straight away. Docker shows it once.

To revoke access later, return to **Personal access tokens**, open the actions
menu on the token's row and choose **Deactivate** or **Delete**. The same list
shows when each token was last used.

## Organisation repositories

Set `namespace` (`DOCKER_NAMESPACE`) to collect an organisation's repositories
instead of your own. The token must belong to a user who can see that
organisation's repositories. It defaults to the username.

Docker also offers organisation access tokens, which are not tied to a user.
Posture has not been tried with one, so this page covers personal access
tokens only.

## Record the credentials

| Value | Config key | Environment variable |
| --- | --- | --- |
| Docker ID (username) | `username` | `DOCKER_USERNAME` |
| Personal access token | `token` | `DOCKER_TOKEN` |
| Organisation to collect (optional) | `namespace` | `DOCKER_NAMESPACE` |

## Check it worked

Set `DOCKER_USERNAME` and `DOCKER_TOKEN` in your environment or `.env`, then
pull a few records:

```python
from posture import CCM

ccm = CCM("docker", record_limit=5)
print(ccm.collect("repositories").head())
```

A table of rows means the credential works. See the [Docker Hub collector page](../collectors/docker.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The username or token is wrong, expired, deactivated or revoked. | Compare each value with the table above and with the environment variable it is set in, then create a new token if needed. |
| A permission denied error (HTTP 403) | The token authenticates but cannot read this table. | Check the permission level in the steps above, then retry. |
| Only public repositories appear | The token was created with Repo Public Read-only. | Create a new token with **Repo Read-only**. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/docker.md). |
