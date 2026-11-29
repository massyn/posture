"""Manifest for the JFrog collector: one entry per table, columns read off the
live API responses of a JFrog Platform (Artifactory 7.x, Xray 3.x, Access,
Catalog). Kept beside ``jfrog.py`` so the collector holds only transport."""

from __future__ import annotations

from typing import Any

MANIFEST: dict[str, dict[str, Any]] = {
    # ----- Artifactory ---------------------------------------------------
    "artifactory_repositories": {
        # One row per repository: the list call gives the repo keys, one
        # detail call per key gives its full configuration. ``config`` keeps
        # the whole detail document (secrets redacted) for the package-type
        # specific settings the named columns don't cover.
        "endpoint": "/artifactory/api/repositories",
        "columns": {
            "repo_key": ("key", "str"),
            "rclass": ("rclass", "str"),
            "package_type": ("packageType", "str"),
            "description": ("description", "str"),
            "notes": ("notes", "str"),
            "project_key": ("projectKey", "str"),
            "environments": ("environments", "json"),
            "url": ("_list_url", "str"),
            "includes_pattern": ("includesPattern", "str"),
            "excludes_pattern": ("excludesPattern", "str"),
            "repo_layout_ref": ("repoLayoutRef", "str"),
            "checksum_policy_type": ("checksumPolicyType", "str"),
            "handle_releases": ("handleReleases", "bool"),
            "handle_snapshots": ("handleSnapshots", "bool"),
            "blacked_out": ("blackedOut", "bool"),
            "xray_index": ("xrayIndex", "bool"),
            "xray_data_ttl": ("xrayDataTtl", "int"),
            "priority_resolution": ("priorityResolution", "bool"),
            "archive_browsing_enabled": ("archiveBrowsingEnabled", "bool"),
            "download_redirect": ("downloadRedirect", "bool"),
            "property_sets": ("propertySets", "json"),
            "virtual_repositories": ("repositories", "json"),
            "default_deployment_repo": ("defaultDeploymentRepo", "str"),
            "remote_offline": ("offline", "bool"),
            "remote_store_artifacts_locally": ("storeArtifactsLocally", "bool"),
            "remote_retrieval_cache_period_secs": ("retrievalCachePeriodSecs", "int"),
            "remote_hard_fail": ("hardFail", "bool"),
            "config": ("_config", "json"),
        },
    },
    "artifactory_storage_info": {
        # One row per repository in the storage summary, plus Artifactory's
        # own TOTAL row (repo_key "TOTAL").
        "endpoint": "/artifactory/api/storageinfo",
        "record_path": "repositoriesSummaryList",
        "columns": {
            "repo_key": ("repoKey", "str"),
            "repo_type": ("repoType", "str"),
            "package_type": ("packageType", "str"),
            "project_key": ("projectKey", "str"),
            "folders_count": ("foldersCount", "int"),
            "files_count": ("filesCount", "int"),
            "items_count": ("itemsCount", "int"),
            "used_space": ("usedSpace", "str"),
            "used_space_bytes": ("usedSpaceInBytes", "int"),
            "percentage": ("percentage", "str"),
            "storage_type": ("$parent.fileStoreSummary.storageType", "str"),
            "storage_directory": ("$parent.fileStoreSummary.storageDirectory", "str"),
        },
    },
    "artifactory_users": {
        "endpoint": "/artifactory/api/security/users",
        "columns": {
            "name": ("name", "str"),
            "email": ("email", "str"),
            "realm": ("realm", "str"),
            "status": ("status", "str"),
            "admin": ("admin", "bool"),
            "groups": ("groups", "json"),
            "profile_updatable": ("profileUpdatable", "bool"),
            "disable_ui_access": ("disableUIAccess", "bool"),
            "internal_password_disabled": ("internalPasswordDisabled", "bool"),
            "mfa_status": ("mfaStatus", "str"),
            "offline_mode": ("offlineMode", "bool"),
            "policy_viewer": ("policyViewer", "bool"),
            "policy_manager": ("policyManager", "bool"),
            "watch_manager": ("watchManager", "bool"),
            "reports_manager": ("reportsManager", "bool"),
            "last_logged_in": ("lastLoggedIn", "datetime"),
            "last_logged_in_millis": ("lastLoggedInMillis", "int"),
        },
    },
    "artifactory_groups": {
        "endpoint": "/artifactory/api/security/groups",
        "columns": {
            "name": ("name", "str"),
            "description": ("description", "str"),
            "realm": ("realm", "str"),
            "auto_join": ("autoJoin", "bool"),
            "admin_privileges": ("adminPrivileges", "bool"),
            "external": ("external", "bool"),
            "user_names": ("userNames", "json"),
        },
    },
    "artifactory_permissions": {
        # The v2 permission target: repo / build / release-bundle sections,
        # each with its actions per user and group, repositories and patterns.
        "endpoint": "/artifactory/api/v2/security/permissions",
        "columns": {
            "name": ("name", "str"),
            "repo": ("repo", "json"),
            "build": ("build", "json"),
            "release_bundle": ("releaseBundle", "json"),
            "repositories": ("repo.repositories", "json"),
        },
    },
    "artifactory_artifacts": {
        # One row per file (AQL ``items``). Sorted and paged by offset, so a
        # large instance is slow: cap it with record_limit, or narrow it with
        # the ``repos`` kwarg.
        "endpoint": "/artifactory/api/search/aql",
        "columns": {
            "repo": ("repo", "str"),
            "path": ("path", "str"),
            "name": ("name", "str"),
            "type": ("type", "str"),
            "size": ("size", "int"),
            "created": ("created", "datetime"),
            "created_by": ("created_by", "str"),
            "modified": ("modified", "datetime"),
            "modified_by": ("modified_by", "str"),
            "updated": ("updated", "datetime"),
            "sha1": ("actual_sha1", "str"),
            "sha256": ("sha256", "str"),
        },
    },
    # ----- Xray ----------------------------------------------------------
    "xray_violations": {
        # One row per violation. The ``filters`` kwarg is passed straight to
        # Xray's violations filter object (e.g. min_severity, watch_name).
        "endpoint": "/xray/api/v1/violations",
        "columns": {
            "issue_id": ("issue_id", "str"),
            "watch_name": ("watch_name", "str"),
            "type": ("type", "str"),
            "severity": ("severity", "str"),
            "created": ("created", "datetime"),
            "description": ("description", "str"),
            "short_description": ("extended_information.short_description", "str"),
            "jfrog_research_severity": (
                "extended_information.jfrog_research_severity",
                "str",
            ),
            "infected_components": ("infected_components", "json"),
            "impacted_artifacts": ("impacted_artifacts", "json"),
            "component_physical_paths": ("component_physical_paths", "json"),
            "applicability_details": ("applicability_details", "json"),
            "extended_information": ("extended_information", "json"),
            "violation_details_url": ("violation_details_url", "str"),
            "line_number": ("line_number", "int"),
        },
    },
    "xray_watches": {
        "endpoint": "/xray/api/v2/watches",
        "columns": {
            "watch_id": ("general_data.id", "str"),
            "name": ("general_data.name", "str"),
            "description": ("general_data.description", "str"),
            "active": ("general_data.active", "bool"),
            "project_key": ("general_data.project_key", "str"),
            "resources": ("project_resources.resources", "json"),
            "assigned_policies": ("assigned_policies", "json"),
            "ticket_generation": ("ticket_generation", "json"),
        },
    },
    "xray_policies": {
        "endpoint": "/xray/api/v2/policies",
        "columns": {
            "name": ("name", "str"),
            "type": ("type", "str"),
            "description": ("description", "str"),
            "author": ("author", "str"),
            "created": ("created", "datetime"),
            "modified": ("modified", "datetime"),
            "project_key": ("project_key", "str"),
            "rules": ("rules", "json"),
            "watches": ("watches", "json"),
        },
    },
    "xray_ignore_rules": {
        "endpoint": "/xray/api/v1/ignore_rules",
        "columns": {
            "rule_id": ("id", "str"),
            "author": ("author", "str"),
            "created": ("created", "datetime"),
            "expires_at": ("expires_at", "datetime"),
            "is_expired": ("is_expired", "bool"),
            "notes": ("notes", "str"),
            "project_key": ("project_key", "str"),
            "ignore_filters": ("ignore_filters", "json"),
        },
    },
    "xray_repositories": {
        # Which repositories Xray indexes and which it does not.
        "endpoint": "/xray/api/v1/binMgr/{bin_mgr_id}/repos",
        "columns": {
            "bin_mgr_id": ("_bin_mgr_id", "str"),
            "repo_key": ("name", "str"),
            "repo_type": ("type", "str"),
            "package_type": ("pkg_type", "str"),
            "indexed": ("_indexed", "bool"),
        },
    },
    # ----- Access --------------------------------------------------------
    "access_projects": {
        "endpoint": "/access/api/v1/projects",
        "columns": {
            "project_key": ("project_key", "str"),
            "display_name": ("display_name", "str"),
            "description": ("description", "str"),
            "storage_quota_bytes": ("storage_quota_bytes", "int"),
            "soft_limit": ("soft_limit", "bool"),
            "created": ("created", "datetime"),
            "modified": ("modified", "datetime"),
            "admin_privileges": ("admin_privileges", "json"),
        },
    },
    "access_project_roles": {
        "endpoint": "/access/api/v1/projects/{project_key}/roles",
        "requires": "access_projects",
        "columns": {
            "project_key": ("_project_key", "str"),
            "name": ("name", "str"),
            "description": ("description", "str"),
            "type": ("type", "str"),
            "environments": ("environments", "json"),
            "actions": ("actions", "json"),
        },
    },
    "access_tokens": {
        "endpoint": "/access/api/v1/tokens",
        "columns": {
            "token_id": ("token_id", "str"),
            "subject": ("subject", "str"),
            "issuer": ("issuer", "str"),
            "audience": ("audience", "str"),
            "description": ("description", "str"),
            "scope": ("scope", "str"),
            "refreshable": ("refreshable", "bool"),
            "issued_at": ("issued_at", "datetime"),
            "expiry": ("expiry", "datetime"),
            "last_used": ("last_used", "datetime"),
        },
    },
    # ----- Catalog -------------------------------------------------------
    "catalog_packages": {
        "endpoint": "/catalog/api/v1/custom/graphql",
        "columns": {
            "name": ("name", "str"),
            "type": ("type", "str"),
            "namespace": ("namespace", "str"),
            "ecosystem": ("ecosystem", "str"),
        },
    },
    "catalog_labels": {
        "endpoint": "/catalog/api/v1/custom/graphql",
        "columns": {
            "name": ("name", "str"),
            "description": ("description", "str"),
            "created_at": ("createdAt", "datetime"),
        },
    },
}
