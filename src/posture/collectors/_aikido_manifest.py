"""Manifest for the Aikido collector: one entry per table, columns read off the
public REST API reference (https://apidocs.aikido.dev/) and checked against the
live responses of a real workspace. Kept beside ``aikido.py`` so the collector
holds only transport.

``endpoint`` is the path under the regional ``/api/public/v1`` base, ``page_size``
the ``per_page`` the collector asks for, and ``params`` the default query
parameters (a ``collect()`` kwarg of the same name overrides them). A resource
without ``page_size`` is a single unpaginated call.
"""

from __future__ import annotations

from typing import Any

_PARENT_ID = "$parent.id"

# Every Aikido date is a unix timestamp in seconds, which parse() reads by
# magnitude, so no format hint is declared anywhere.

MANIFEST: dict[str, dict[str, Any]] = {
    "issues": {
        # Every issue in the workspace, whatever its status: open, ignored,
        # snoozed or closed. One row per issue; an issue group (the unit the
        # Aikido feed shows) is its ``group_id``.
        "endpoint": "/issues/export",
        "page_size": 1000,
        "params": {"format": "json", "filter_status": "all"},
        "columns": {
            "id": ("id", "str"),
            "group_id": ("group_id", "str"),
            "type": ("type", "str"),
            "rule": ("rule", "str"),
            "rule_id": ("rule_id", "str"),
            "attack_surface": ("attack_surface", "str"),
            "severity": ("severity", "str"),
            "severity_score": ("severity_score", "int"),
            "original_cvss_severity_score": ("original_cvss_severity_score", "int"),
            "status": ("status", "str"),
            "exploitability": ("exploitability", "str"),
            "affected_package": ("affected_package", "str"),
            "installed_version": ("installed_version", "str"),
            "patched_versions": ("patched_versions", "json"),
            "cve_id": ("cve_id", "str"),
            "cwe_classes": ("cwe_classes", "json"),
            "affected_file": ("affected_file", "str"),
            "start_line": ("start_line", "int"),
            "end_line": ("end_line", "int"),
            "programming_language": ("programming_language", "str"),
            "license_type": ("license_type", "str"),
            "code_repo_id": ("code_repo_id", "str"),
            "code_repo_name": ("code_repo_name", "str"),
            "code_repo_branch_name": ("code_repo_branch_name", "str"),
            "container_repo_id": ("container_repo_id", "str"),
            "container_repo_name": ("container_repo_name", "str"),
            "cloud_id": ("cloud_id", "str"),
            "cloud_name": ("cloud_name", "str"),
            "cloud_resource_id": ("cloud_resource_id", "str"),
            "domain_id": ("domain_id", "str"),
            "domain_name": ("domain_name", "str"),
            "virtual_machine_id": ("virtual_machine_id", "str"),
            "virtual_machine_name": ("virtual_machine_name", "str"),
            "pentest_project_id": ("pentest_project_id", "str"),
            "assessment_id": ("assessment_id", "str"),
            "sla_days": ("sla_days", "int"),
            "sla_remediate_by": ("sla_remediate_by", "datetime"),
            "first_detected_at": ("first_detected_at", "datetime"),
            "actionable_at": ("actionable_at", "datetime"),
            "snooze_until": ("snooze_until", "datetime"),
            "ignored_at": ("ignored_at", "datetime"),
            "ignored_by": ("ignored_by", "str"),
            "closed_at": ("closed_at", "datetime"),
        },
    },
    "issue_groups": {
        # The feed: open issue groups, highest priority first. Pass
        # ``filter_status`` ("closed", "snoozed", "ignored") for the others.
        "endpoint": "/open-issue-groups",
        "page_size": 100,
        "has_next_header": "X-Has-Next-Page",
        "params": {},
        "columns": {
            "id": ("id", "str"),
            "type": ("type", "str"),
            "title": ("title", "str"),
            "description": ("description", "str"),
            "severity": ("severity", "str"),
            "severity_score": ("severity_score", "int"),
            "group_status": ("group_status", "str"),
            "time_to_fix_minutes": ("time_to_fix_minutes", "int"),
            "how_to_fix": ("how_to_fix", "str"),
            "related_cve_ids": ("related_cve_ids", "json"),
            "first_detected_at": ("first_detected_at", "datetime"),
        },
    },
    "issue_group_locations": {
        "derived_from": "issue_groups",
        "record_path": "locations",
        "columns": {
            "issue_group_id": (_PARENT_ID, "str"),
            "location_id": ("id", "str"),
            "name": ("name", "str"),
            "type": ("type", "str"),
        },
    },
    "code_repos": {
        "endpoint": "/repositories/code",
        "page_size": 200,
        "params": {
            "include_inactive": "true",
            "include_labels": "true",
            "include_config_issues_info": "true",
        },
        "columns": {
            "id": ("id", "str"),
            "name": ("name", "str"),
            "project": ("project", "str"),
            "provider": ("provider", "str"),
            "external_repo_id": ("external_repo_id", "str"),
            "external_repo_numeric_id": ("external_repo_numeric_id", "str"),
            "url": ("url", "str"),
            "branch": ("branch", "str"),
            "active": ("active", "bool"),
            "connectivity": ("connectivity", "str"),
            "sensitivity": ("sensitivity", "str"),
            "last_scanned_at": ("last_scanned_at", "datetime"),
            "has_missing_lockfile": ("has_missing_lockfile", "bool"),
            "has_faulty_lockfile": ("has_faulty_lockfile", "bool"),
            "scan_error": ("scan_error", "str"),
        },
    },
    "code_repo_labels": {
        "derived_from": "code_repos",
        "record_path": "labels",
        "columns": {
            "code_repo_id": (_PARENT_ID, "str"),
            "label_id": ("id", "str"),
            "name": ("name", "str"),
            "is_imported": ("is_imported", "bool"),
        },
    },
    "containers": {
        "endpoint": "/containers",
        "page_size": 100,
        "params": {
            "filter_status": "all",
            "include_is_running": "true",
            "include_sensitivity": "true",
            "include_connectivity": "true",
            "include_labels": "true",
        },
        "columns": {
            "id": ("id", "str"),
            "name": ("name", "str"),
            "provider": ("provider", "str"),
            "cloud_id": ("cloud_id", "str"),
            "registry_id": ("registry_id", "str"),
            "registry_name": ("registry_name", "str"),
            "tag": ("tag", "str"),
            "distro": ("distro", "str"),
            "distro_version": ("distro_version", "str"),
            "linked_code_repo_id": ("linked_code_repo_id", "str"),
            "is_active": ("is_active", "bool"),
            "is_empty": ("is_empty", "bool"),
            "is_running": ("is_running", "bool"),
            "exposed_via": ("exposed_via", "str"),
            "connectivity": ("connectivity", "str"),
            "sensitivity": ("sensitivity", "str"),
            "last_scanned_tag": ("last_scanned_tag", "str"),
            "last_scanned_digest": ("last_scanned_digest", "str"),
            "last_scanned_at": ("last_scanned_at", "datetime"),
            "last_pushed_at": ("last_pushed_at", "datetime"),
            "created_at": ("created_at", "datetime"),
        },
    },
    "container_labels": {
        "derived_from": "containers",
        "record_path": "labels",
        "columns": {
            "container_id": (_PARENT_ID, "str"),
            "label_id": ("id", "str"),
            "name": ("name", "str"),
            "is_imported": ("is_imported", "bool"),
        },
    },
    "clouds": {
        "endpoint": "/clouds",
        "page_size": 100,
        "params": {},
        "columns": {
            "id": ("id", "str"),
            "name": ("name", "str"),
            "provider": ("provider", "str"),
            "environment": ("environment", "str"),
            "external_id": ("external_id", "str"),
            "last_scanned_at": ("last_scanned_at", "datetime"),
        },
    },
    "domains": {
        "endpoint": "/domains",
        "page_size": 100,
        "params": {},
        "columns": {
            "id": ("id", "str"),
            "domain": ("domain", "str"),
            "kind": ("kind", "str"),
            "is_auth_configured": ("is_auth_configured", "bool"),
            "scan_frequency": ("scan_frequency", "str"),
            "last_scanned_at": ("last_scanned_at", "datetime"),
            "linked_resource_type": ("linked_resource.type", "str"),
            "linked_resource_id": ("linked_resource.id", "str"),
        },
    },
    "virtual_machines": {
        "endpoint": "/virtual-machines",
        # The API rejects anything above 20 here (verified live); its
        # reference documents no maximum.
        "page_size": 20,
        "params": {"include_os_info": 1},
        "columns": {
            "id": ("id", "str"),
            "name": ("name", "str"),
            "active": ("active", "bool"),
            "cloud_id": ("cloud_id", "str"),
            "cloud_kind": ("cloud_kind", "str"),
            "external_id": ("external_id", "str"),
            "region": ("region", "str"),
            "environment": ("environment", "str"),
            "purpose": ("purpose", "str"),
            "os": ("os", "str"),
            "os_version": ("os_version", "str"),
            "instance_count": ("instance_count", "int"),
            "count_open_issues": ("count_open_issues", "int"),
            "count_ignored_issues": ("count_ignored_issues", "int"),
            "latest_snapshot_id": ("latest_snapshot_id", "str"),
            "created_at": ("created_at", "datetime"),
            "last_scanned_at": ("last_scanned_at", "datetime"),
        },
    },
    "teams": {
        "endpoint": "/teams",
        "page_size": 100,
        "params": {},
        "columns": {
            "id": ("id", "str"),
            "name": ("name", "str"),
            "active": ("active", "bool"),
            "external_source": ("external_source", "str"),
            "external_source_id": ("external_source_id", "str"),
        },
    },
    "team_responsibilities": {
        "derived_from": "teams",
        "record_path": "responsibilities",
        "columns": {
            "team_id": (_PARENT_ID, "str"),
            "resource_id": ("id", "str"),
            "resource_type": ("type", "str"),
            "included_paths": ("included_paths", "json"),
            "excluded_paths": ("excluded_paths", "json"),
        },
    },
    "users": {
        # The one unpaginated list; ``include_inactive`` keeps disabled users
        # in the snapshot (``active`` tells them apart).
        "endpoint": "/users",
        "params": {"include_inactive": 1},
        "columns": {
            "id": ("id", "str"),
            "full_name": ("full_name", "str"),
            "email": ("email", "str"),
            "active": ("active", "bool"),
            "role": ("role", "str"),
            "auth_type": ("auth_type", "str"),
            "last_login_timestamp": ("last_login_timestamp", "datetime"),
        },
    },
}
