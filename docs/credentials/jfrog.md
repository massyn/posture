# JFrog: credential setup

[← back to collector docs](../collectors/jfrog.md)

One JFrog Platform URL and one access token cover every service the collector
reads: Artifactory, Xray, Access and Catalog. The token carries the permissions
of the user it belongs to, so the collector sees exactly what that user sees.

## Create the token

Verified: an identity token generated from a user profile works for every
table.

* Sign in to the JFrog Platform as the user the collector should act as.
* Open the user menu (top right) and select **Edit Profile**.
* Under **Authentication Settings**, generate an **Identity Token** and give it
  a description such as `CCM`. Set an expiry that matches your rotation policy.
* Copy the token. It is shown only once.

Legacy API keys are deprecated by JFrog and are not supported: the collector
sends the token as `Authorization: Bearer`.

## What the user needs to read

The collector only reads. Each service fails on its own when the user cannot
read it, with the HTTP status and path in the error, so a user with partial
rights still collects the tables they can reach.

| Service | Tables | Needs |
| --- | --- | --- |
| Artifactory | `artifactory_repositories`, `artifactory_storage_info`, `artifactory_users`, `artifactory_groups`, `artifactory_permissions` | An administrator. These endpoints list platform-wide security and storage settings. |
| Artifactory | `artifactory_artifacts` | Read access to the repositories you want listed. |
| Xray | `xray_violations`, `xray_watches`, `xray_policies`, `xray_ignore_rules`, `xray_repositories` | Xray enabled on the tenant, and a user who can view watches, policies and violations. |
| Access | `access_projects`, `access_project_roles`, `access_tokens` | An administrator, to see every project and token. |
| Catalog | `catalog_packages`, `catalog_labels` | Catalog enabled on the tenant (a higher licence tier). |

The exact minimum non-administrator permissions for the Xray, Access and
Catalog rows were not verified: the token used for development belonged to an
administrator. Treat those rows as the expected shape, and tighten them once
you have tried a restricted user.

## Record the credentials

Store the following values securely: they map directly to the collector's
config:

| Value | Config key | Environment variable |
| --- | --- | --- |
| Platform URL (e.g. `https://acme.jfrog.io`) | `endpoint` | `JFROG_ENDPOINT` |
| Identity token | `token` | `JFROG_TOKEN` |

Give `endpoint` without a path such as `/artifactory`; the collector adds the
service paths itself.
