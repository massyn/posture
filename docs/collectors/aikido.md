# Aikido Security

For anyone collecting from Aikido Security: the configuration it needs and the columns of each table.

[Back to the index](index.md)

## Environment variables

| Config key | Environment variable |
| --- | --- |
| `client_id` | `AIKIDO_CLIENT_ID` |
| `secret_key` | `AIKIDO_SECRET_KEY` |

### Optional

| Config key | Environment variable |
| --- | --- |
| `region` | `AIKIDO_REGION` |

## Example

```python
from posture import CCM

ccm = CCM("aikido")  # credentials from AIKIDO_CLIENT_ID, AIKIDO_SECRET_KEY
df = ccm.collect("clouds")
df = ccm.collect("code_repo_labels")
df = ccm.collect("code_repos")
df = ccm.collect("container_labels")
df = ccm.collect("containers")
df = ccm.collect("domains")
df = ccm.collect("issue_group_locations")
df = ccm.collect("issue_groups")
df = ccm.collect("issues")
df = ccm.collect("team_responsibilities")
df = ccm.collect("teams")
df = ccm.collect("users")
df = ccm.collect("virtual_machines")
```

## Example: export every table to CSV

```python
from pathlib import Path

from posture import CCM

ccm = CCM("aikido")  # credentials from AIKIDO_CLIENT_ID, AIKIDO_SECRET_KEY

output_dir = Path("output")
output_dir.mkdir(exist_ok=True)

for table in ccm.tables():
    df = ccm.collect(table)
    df.to_csv(output_dir / f"{table}.csv", index=False)
```

## Tables

- [clouds](#clouds)
- [code_repo_labels](#code_repo_labels)
- [code_repos](#code_repos)
- [container_labels](#container_labels)
- [containers](#containers)
- [domains](#domains)
- [issue_group_locations](#issue_group_locations)
- [issue_groups](#issue_groups)
- [issues](#issues)
- [team_responsibilities](#team_responsibilities)
- [teams](#teams)
- [users](#users)
- [virtual_machines](#virtual_machines)

### clouds

| Column | Type |
| --- | --- |
| `id` | `str` |
| `name` | `str` |
| `provider` | `str` |
| `environment` | `str` |
| `external_id` | `str` |
| `last_scanned_at` | `datetime` |

### code_repo_labels

Derived from [`code_repos`](#code_repos). No separate network call.

| Column | Type |
| --- | --- |
| `code_repo_id` | `str` |
| `label_id` | `str` |
| `name` | `str` |
| `is_imported` | `bool` |

### code_repos

| Column | Type |
| --- | --- |
| `id` | `str` |
| `name` | `str` |
| `project` | `str` |
| `provider` | `str` |
| `external_repo_id` | `str` |
| `external_repo_numeric_id` | `str` |
| `url` | `str` |
| `branch` | `str` |
| `active` | `bool` |
| `connectivity` | `str` |
| `sensitivity` | `str` |
| `last_scanned_at` | `datetime` |
| `has_missing_lockfile` | `bool` |
| `has_faulty_lockfile` | `bool` |
| `scan_error` | `str` |

### container_labels

Derived from [`containers`](#containers). No separate network call.

| Column | Type |
| --- | --- |
| `container_id` | `str` |
| `label_id` | `str` |
| `name` | `str` |
| `is_imported` | `bool` |

### containers

| Column | Type |
| --- | --- |
| `id` | `str` |
| `name` | `str` |
| `provider` | `str` |
| `cloud_id` | `str` |
| `registry_id` | `str` |
| `registry_name` | `str` |
| `tag` | `str` |
| `distro` | `str` |
| `distro_version` | `str` |
| `linked_code_repo_id` | `str` |
| `is_active` | `bool` |
| `is_empty` | `bool` |
| `is_running` | `bool` |
| `exposed_via` | `str` |
| `connectivity` | `str` |
| `sensitivity` | `str` |
| `last_scanned_tag` | `str` |
| `last_scanned_digest` | `str` |
| `last_scanned_at` | `datetime` |
| `last_pushed_at` | `datetime` |
| `created_at` | `datetime` |

### domains

| Column | Type |
| --- | --- |
| `id` | `str` |
| `domain` | `str` |
| `kind` | `str` |
| `is_auth_configured` | `bool` |
| `scan_frequency` | `str` |
| `last_scanned_at` | `datetime` |
| `linked_resource_type` | `str` |
| `linked_resource_id` | `str` |

### issue_group_locations

Derived from [`issue_groups`](#issue_groups). No separate network call.

| Column | Type |
| --- | --- |
| `issue_group_id` | `str` |
| `location_id` | `str` |
| `name` | `str` |
| `type` | `str` |

### issue_groups

| Column | Type |
| --- | --- |
| `id` | `str` |
| `type` | `str` |
| `title` | `str` |
| `description` | `str` |
| `severity` | `str` |
| `severity_score` | `int` |
| `group_status` | `str` |
| `time_to_fix_minutes` | `int` |
| `how_to_fix` | `str` |
| `related_cve_ids` | `json` |
| `first_detected_at` | `datetime` |

### issues

| Column | Type |
| --- | --- |
| `id` | `str` |
| `group_id` | `str` |
| `type` | `str` |
| `rule` | `str` |
| `rule_id` | `str` |
| `attack_surface` | `str` |
| `severity` | `str` |
| `severity_score` | `int` |
| `original_cvss_severity_score` | `int` |
| `status` | `str` |
| `exploitability` | `str` |
| `affected_package` | `str` |
| `installed_version` | `str` |
| `patched_versions` | `json` |
| `cve_id` | `str` |
| `cwe_classes` | `json` |
| `affected_file` | `str` |
| `start_line` | `int` |
| `end_line` | `int` |
| `programming_language` | `str` |
| `license_type` | `str` |
| `code_repo_id` | `str` |
| `code_repo_name` | `str` |
| `code_repo_branch_name` | `str` |
| `container_repo_id` | `str` |
| `container_repo_name` | `str` |
| `cloud_id` | `str` |
| `cloud_name` | `str` |
| `cloud_resource_id` | `str` |
| `domain_id` | `str` |
| `domain_name` | `str` |
| `virtual_machine_id` | `str` |
| `virtual_machine_name` | `str` |
| `pentest_project_id` | `str` |
| `assessment_id` | `str` |
| `sla_days` | `int` |
| `sla_remediate_by` | `datetime` |
| `first_detected_at` | `datetime` |
| `actionable_at` | `datetime` |
| `snooze_until` | `datetime` |
| `ignored_at` | `datetime` |
| `ignored_by` | `str` |
| `closed_at` | `datetime` |

### team_responsibilities

Derived from [`teams`](#teams). No separate network call.

| Column | Type |
| --- | --- |
| `team_id` | `str` |
| `resource_id` | `str` |
| `resource_type` | `str` |
| `included_paths` | `json` |
| `excluded_paths` | `json` |

### teams

| Column | Type |
| --- | --- |
| `id` | `str` |
| `name` | `str` |
| `active` | `bool` |
| `external_source` | `str` |
| `external_source_id` | `str` |

### users

| Column | Type |
| --- | --- |
| `id` | `str` |
| `full_name` | `str` |
| `email` | `str` |
| `active` | `bool` |
| `role` | `str` |
| `auth_type` | `str` |
| `last_login_timestamp` | `datetime` |

### virtual_machines

| Column | Type |
| --- | --- |
| `id` | `str` |
| `name` | `str` |
| `active` | `bool` |
| `cloud_id` | `str` |
| `cloud_kind` | `str` |
| `external_id` | `str` |
| `region` | `str` |
| `environment` | `str` |
| `purpose` | `str` |
| `os` | `str` |
| `os_version` | `str` |
| `instance_count` | `int` |
| `count_open_issues` | `int` |
| `count_ignored_issues` | `int` |
| `latest_snapshot_id` | `str` |
| `created_at` | `datetime` |
| `last_scanned_at` | `datetime` |

