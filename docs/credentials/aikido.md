# Aikido Security: credential setup

[← back to collector docs](../collectors/aikido.md)

These steps create a dedicated, read-only API client for the CCM
integration. Aikido's public API uses OAuth2 client credentials, and each
client carries only the scopes you tick when you create it.

## Create the API client

* Log in to Aikido as a workspace administrator.
* Go to **Settings** > **Integrations** > **Aikido API**
  (`https://app.aikido.dev/settings/integrations/api/aikido/rest`).
* Create a new client and name it `CCM - Read Only`. (Unverified: the menu
  path is taken from the API documentation's link and the scope names from
  its API reference, not from a walk through the console.)
* Grant only the read scopes the collector uses:

| Scope | Tables |
| --- | --- |
| `issues:read` | `issues`, `issue_groups`, `issue_group_locations` |
| `repositories:read` | `code_repos`, `code_repo_labels`, `containers`, `container_labels` |
| `clouds:read` | `clouds` |
| `domains:read` | `domains` |
| `virtual_machines:read` | `virtual_machines` |
| `teams:read` | `teams`, `team_responsibilities` |
| `users:read` | `users` |

* Leave every `:write` scope off. A scope you leave out only fails its own
  tables, so a narrower client is fine if you do not need them all.
* Copy the client id (it starts with `AIK_CLIENT_`) and the secret. The
  secret is shown once.

Note which region your workspace is in. It is the host you sign in to:
`app.aikido.dev` is `eu`, `app.us.aikido.dev` is `us`, `app.au.aikido.dev`
is `au` and `app.me.aikido.dev` is `me`.

Aikido allows 20 API calls a minute per workspace. The collector backs off on
a 429, so a large workspace takes longer rather than failing.

## Record the credentials

Store the following values securely: they map directly to the collector's
config:

| Value | Config key | Environment variable |
| --- | --- | --- |
| Client ID | `client_id` | `AIKIDO_CLIENT_ID` |
| Client secret | `secret_key` | `AIKIDO_SECRET_KEY` |
| Region (`eu`, `us`, `au` or `me`; optional, default `eu`) | `region` | `AIKIDO_REGION` |
