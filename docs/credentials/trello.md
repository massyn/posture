# Trello credential setup

[Back to the Trello collector page](../collectors/trello.md)

Trello authenticates with a per-account API key plus a token that inherits
whatever access the authorising user has to their boards. There is no
separate read-only role to assign, so scope this to a dedicated account
with access to only the boards you want collected, rather than a personal
admin account.

## Get the API key

* Log in to Trello as the account you want the integration to run as.
* Go to <https://trello.com/power-ups/admin> and create (or select) a
  Power-Up/App. This is what Trello's API key is scoped to.
* Under the app's **API key** tab, copy the key value.

## Generate the token

* From the same API key page, follow the **Token** link (or visit
  `https://trello.com/1/authorize?expiration=never&scope=read&response_type=token&name=CCM&key={API_KEY}`,
  substituting your key) and authorise with **read**-only scope.
* Copy the token value once it's issued.

## Record the credentials

Store the following values securely. These map directly to the collector's
required config:

| Value | Config key | Environment variable |
| --- | --- | --- |
| API Key | `api_key` | `TRELLO_API_KEY` |
| Token | `token` | `TRELLO_TOKEN` |

`board` (`TRELLO_BOARD`) is optional. Set it to a board id to default
`cards` collection to that single board instead of every board the
account can see.

**Caveat:** the token's access is exactly the authorising account's board
access. Trello has no admin console equivalent to Okta's Read Only
Administrator role, so least-privilege here means choosing which boards the
authorising account belongs to, not a token permission you configure
separately.

## Check it worked

Set `TRELLO_API_KEY`, `TRELLO_TOKEN` in your environment or `.env`, then pull a few records:

```python
from posture import CCM

ccm = CCM("trello", record_limit=5)
print(ccm.collect("boards").head())
```

A table of rows means the credential works. See the [Trello collector page](../collectors/trello.md) for the other tables.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `AuthenticationError` | The credential is wrong, expired or revoked, or points at the wrong tenant or region. | Compare each value with the table above and with the environment variable it is set in, then create a new credential if needed. |
| A permission denied error (HTTP 403) | The credential authenticates but its role or scope cannot read this table. | Check the permissions granted in the steps above, then retry. |
| `ResourceUnknown` | The table name is misspelt. | Use a name from the [collector page](../collectors/trello.md). |
