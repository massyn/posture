# Docker Hub

For anyone collecting from Docker Hub: the configuration it needs and the columns of each table.

[Back to the index](index.md)

## Environment variables

| Config key | Environment variable |
| --- | --- |
| `username` | `DOCKER_USERNAME` |
| `token` | `DOCKER_TOKEN` |

### Optional

| Config key | Environment variable |
| --- | --- |
| `namespace` | `DOCKER_NAMESPACE` |

## Example

```python
from posture import CCM

ccm = CCM("docker")  # credentials from DOCKER_USERNAME, DOCKER_TOKEN
df = ccm.collect("repositories")
df = ccm.collect("tag_images")
df = ccm.collect("tags")
```

## Example: export every table to CSV

```python
from pathlib import Path

from posture import CCM

ccm = CCM("docker")  # credentials from DOCKER_USERNAME, DOCKER_TOKEN

output_dir = Path("output")
output_dir.mkdir(exist_ok=True)

for table in ccm.tables():
    df = ccm.collect(table)
    df.to_csv(output_dir / f"{table}.csv", index=False)
```

## Tables

- [repositories](#repositories)
- [tag_images](#tag_images)
- [tags](#tags)

### repositories

| Column | Type |
| --- | --- |
| `namespace` | `str` |
| `name` | `str` |
| `repository_type` | `str` |
| `description` | `str` |
| `affiliation` | `str` |
| `is_private` | `bool` |
| `is_automated` | `bool` |
| `status` | `int` |
| `status_description` | `str` |
| `pull_count` | `int` |
| `star_count` | `int` |
| `collaborator_count` | `int` |
| `storage_size` | `int` |
| `content_types` | `json` |
| `media_types` | `json` |
| `categories` | `json` |
| `immutable_tags_enabled` | `bool` |
| `immutable_tags_rules` | `json` |
| `permission_read` | `bool` |
| `permission_write` | `bool` |
| `permission_admin` | `bool` |
| `date_registered` | `datetime` |
| `last_updated` | `datetime` |
| `last_modified` | `datetime` |

### tag_images

Derived from [`tags`](#tags). No separate network call.

| Column | Type |
| --- | --- |
| `repository` | `str` |
| `tag` | `str` |
| `tag_digest` | `str` |
| `digest` | `str` |
| `architecture` | `str` |
| `os` | `str` |
| `os_version` | `str` |
| `os_features` | `str` |
| `variant` | `str` |
| `features` | `str` |
| `size` | `int` |
| `status` | `str` |
| `last_pulled` | `datetime` |
| `last_pushed` | `datetime` |

### tags

| Column | Type |
| --- | --- |
| `repository` | `str` |
| `repository_id` | `int` |
| `id` | `int` |
| `name` | `str` |
| `digest` | `str` |
| `tag_status` | `str` |
| `full_size` | `int` |
| `media_type` | `str` |
| `content_type` | `str` |
| `v2` | `bool` |
| `creator` | `int` |
| `last_updater` | `int` |
| `last_updater_username` | `str` |
| `last_updated` | `datetime` |
| `tag_last_pushed` | `datetime` |
| `tag_last_pulled` | `datetime` |

