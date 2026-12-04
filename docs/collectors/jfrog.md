# JFrog

For anyone collecting from JFrog: the configuration it needs and the columns of each table.

[Back to the index](index.md)

## Environment variables

| Config key | Environment variable |
| --- | --- |
| `endpoint` | `JFROG_ENDPOINT` |
| `token` | `JFROG_TOKEN` |


## Example

```python
from posture import CCM

ccm = CCM("jfrog")  # credentials from JFROG_ENDPOINT, JFROG_TOKEN
df = ccm.collect("access_project_roles")
df = ccm.collect("access_projects")
df = ccm.collect("access_tokens")
df = ccm.collect("artifactory_artifacts")
df = ccm.collect("artifactory_groups")
df = ccm.collect("artifactory_permissions")
df = ccm.collect("artifactory_repositories")
df = ccm.collect("artifactory_storage_info")
df = ccm.collect("artifactory_users")
df = ccm.collect("catalog_labels")
df = ccm.collect("catalog_packages")
df = ccm.collect("xray_ignore_rules")
df = ccm.collect("xray_policies")
df = ccm.collect("xray_repositories")
df = ccm.collect("xray_violations")
df = ccm.collect("xray_watches")
```

## Example: export every table to CSV

```python
from pathlib import Path

from posture import CCM

ccm = CCM("jfrog")  # credentials from JFROG_ENDPOINT, JFROG_TOKEN

output_dir = Path("output")
output_dir.mkdir(exist_ok=True)

for table in ccm.tables():
    df = ccm.collect(table)
    df.to_csv(output_dir / f"{table}.csv", index=False)
```

## Tables

- [access_project_roles](#access_project_roles)
- [access_projects](#access_projects)
- [access_tokens](#access_tokens)
- [artifactory_artifacts](#artifactory_artifacts)
- [artifactory_groups](#artifactory_groups)
- [artifactory_permissions](#artifactory_permissions)
- [artifactory_repositories](#artifactory_repositories)
- [artifactory_storage_info](#artifactory_storage_info)
- [artifactory_users](#artifactory_users)
- [catalog_labels](#catalog_labels)
- [catalog_packages](#catalog_packages)
- [xray_ignore_rules](#xray_ignore_rules)
- [xray_policies](#xray_policies)
- [xray_repositories](#xray_repositories)
- [xray_violations](#xray_violations)
- [xray_watches](#xray_watches)

### access_project_roles

| Column | Type |
| --- | --- |
| `project_key` | `str` |
| `name` | `str` |
| `description` | `str` |
| `type` | `str` |
| `environments` | `json` |
| `actions` | `json` |

### access_projects

| Column | Type |
| --- | --- |
| `project_key` | `str` |
| `display_name` | `str` |
| `description` | `str` |
| `storage_quota_bytes` | `int` |
| `soft_limit` | `bool` |
| `created` | `datetime` |
| `modified` | `datetime` |
| `admin_privileges` | `json` |

### access_tokens

| Column | Type |
| --- | --- |
| `token_id` | `str` |
| `subject` | `str` |
| `issuer` | `str` |
| `audience` | `str` |
| `description` | `str` |
| `scope` | `str` |
| `refreshable` | `bool` |
| `issued_at` | `datetime` |
| `expiry` | `datetime` |
| `last_used` | `datetime` |

### artifactory_artifacts

| Column | Type |
| --- | --- |
| `repo` | `str` |
| `path` | `str` |
| `name` | `str` |
| `type` | `str` |
| `size` | `int` |
| `created` | `datetime` |
| `created_by` | `str` |
| `modified` | `datetime` |
| `modified_by` | `str` |
| `updated` | `datetime` |
| `sha1` | `str` |
| `sha256` | `str` |

### artifactory_groups

| Column | Type |
| --- | --- |
| `name` | `str` |
| `description` | `str` |
| `realm` | `str` |
| `auto_join` | `bool` |
| `admin_privileges` | `bool` |
| `external` | `bool` |
| `user_names` | `json` |

### artifactory_permissions

| Column | Type |
| --- | --- |
| `name` | `str` |
| `repo` | `json` |
| `build` | `json` |
| `release_bundle` | `json` |
| `repositories` | `json` |

### artifactory_repositories

| Column | Type |
| --- | --- |
| `repo_key` | `str` |
| `rclass` | `str` |
| `package_type` | `str` |
| `description` | `str` |
| `notes` | `str` |
| `project_key` | `str` |
| `environments` | `json` |
| `url` | `str` |
| `includes_pattern` | `str` |
| `excludes_pattern` | `str` |
| `repo_layout_ref` | `str` |
| `checksum_policy_type` | `str` |
| `handle_releases` | `bool` |
| `handle_snapshots` | `bool` |
| `blacked_out` | `bool` |
| `xray_index` | `bool` |
| `xray_data_ttl` | `int` |
| `priority_resolution` | `bool` |
| `archive_browsing_enabled` | `bool` |
| `download_redirect` | `bool` |
| `property_sets` | `json` |
| `virtual_repositories` | `json` |
| `default_deployment_repo` | `str` |
| `remote_offline` | `bool` |
| `remote_store_artifacts_locally` | `bool` |
| `remote_retrieval_cache_period_secs` | `int` |
| `remote_hard_fail` | `bool` |
| `config` | `json` |

### artifactory_storage_info

| Column | Type |
| --- | --- |
| `repo_key` | `str` |
| `repo_type` | `str` |
| `package_type` | `str` |
| `project_key` | `str` |
| `folders_count` | `int` |
| `files_count` | `int` |
| `items_count` | `int` |
| `used_space` | `str` |
| `used_space_bytes` | `int` |
| `percentage` | `str` |
| `storage_type` | `str` |
| `storage_directory` | `str` |

### artifactory_users

| Column | Type |
| --- | --- |
| `name` | `str` |
| `email` | `str` |
| `realm` | `str` |
| `status` | `str` |
| `admin` | `bool` |
| `groups` | `json` |
| `profile_updatable` | `bool` |
| `disable_ui_access` | `bool` |
| `internal_password_disabled` | `bool` |
| `mfa_status` | `str` |
| `offline_mode` | `bool` |
| `policy_viewer` | `bool` |
| `policy_manager` | `bool` |
| `watch_manager` | `bool` |
| `reports_manager` | `bool` |
| `last_logged_in` | `datetime` |
| `last_logged_in_millis` | `int` |

### catalog_labels

| Column | Type |
| --- | --- |
| `name` | `str` |
| `description` | `str` |
| `created_at` | `datetime` |

### catalog_packages

| Column | Type |
| --- | --- |
| `name` | `str` |
| `type` | `str` |
| `namespace` | `str` |
| `ecosystem` | `str` |

### xray_ignore_rules

| Column | Type |
| --- | --- |
| `rule_id` | `str` |
| `author` | `str` |
| `created` | `datetime` |
| `expires_at` | `datetime` |
| `is_expired` | `bool` |
| `notes` | `str` |
| `project_key` | `str` |
| `ignore_filters` | `json` |

### xray_policies

| Column | Type |
| --- | --- |
| `name` | `str` |
| `type` | `str` |
| `description` | `str` |
| `author` | `str` |
| `created` | `datetime` |
| `modified` | `datetime` |
| `project_key` | `str` |
| `rules` | `json` |
| `watches` | `json` |

### xray_repositories

| Column | Type |
| --- | --- |
| `bin_mgr_id` | `str` |
| `repo_key` | `str` |
| `repo_type` | `str` |
| `package_type` | `str` |
| `indexed` | `bool` |

### xray_violations

| Column | Type |
| --- | --- |
| `issue_id` | `str` |
| `watch_name` | `str` |
| `type` | `str` |
| `severity` | `str` |
| `created` | `datetime` |
| `description` | `str` |
| `short_description` | `str` |
| `jfrog_research_severity` | `str` |
| `infected_components` | `json` |
| `impacted_artifacts` | `json` |
| `component_physical_paths` | `json` |
| `applicability_details` | `json` |
| `extended_information` | `json` |
| `violation_details_url` | `str` |
| `line_number` | `int` |

### xray_watches

| Column | Type |
| --- | --- |
| `watch_id` | `str` |
| `name` | `str` |
| `description` | `str` |
| `active` | `bool` |
| `project_key` | `str` |
| `resources` | `json` |
| `assigned_policies` | `json` |
| `ticket_generation` | `json` |

