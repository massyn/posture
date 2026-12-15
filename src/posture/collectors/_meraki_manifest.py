"""Column manifest for the Cisco Meraki collector (see meraki.py).

Built from the Meraki Dashboard API v1 reference (version 1.77.0), not from a
live tenant. Secrets the API can return (SSID pre-shared keys, the network
enrolment string) are deliberately not listed, so they never reach a row.
"""

from __future__ import annotations

from typing import Any

# Injected client-side by the collector (see meraki.py).
_ORGANIZATION = {
    "organization_id": ("_organization_id", "str"),
    "organization_name": ("_organization_name", "str"),
}
_NETWORK = {
    **_ORGANIZATION,
    "network_id": ("_network_id", "str"),
    "network_name": ("_network_name", "str"),
}


def _version(prefix: str, path: str) -> dict[str, tuple]:
    """Columns for a firmware version object (``toVersion``/``fromVersion``)."""
    return {
        f"{prefix}_id": (f"{path}.id", "str"),
        f"{prefix}_short_name": (f"{path}.shortName", "str"),
        f"{prefix}_firmware": (f"{path}.firmware", "str"),
        f"{prefix}_release_type": (f"{path}.releaseType", "str"),
        f"{prefix}_release_date": (f"{path}.releaseDate", "datetime"),
    }


MANIFEST: dict[str, dict[str, Any]] = {
    "organizations": {
        "columns": {
            "id": ("id", "str"),
            "name": ("name", "str"),
            "url": ("url", "str"),
            "api_enabled": ("api.enabled", "bool"),
            "licensing_model": ("licensing.model", "str"),
            "cloud_region_name": ("cloud.region.name", "str"),
            "cloud_region_host_name": ("cloud.region.host.name", "str"),
            "management_details": ("management.details", "json"),
        },
    },
    "networks": {
        "requires": "organizations",
        "columns": {
            **_ORGANIZATION,
            "id": ("id", "str"),
            "name": ("name", "str"),
            "product_types": ("productTypes", "json"),
            "time_zone": ("timeZone", "str"),
            "tags": ("tags", "json"),
            "url": ("url", "str"),
            "notes": ("notes", "str"),
            "is_bound_to_config_template": ("isBoundToConfigTemplate", "bool"),
        },
    },
    "devices": {
        "requires": "organizations",
        "columns": {
            **_ORGANIZATION,
            "serial": ("serial", "str"),
            "name": ("name", "str"),
            "model": ("model", "str"),
            "product_type": ("productType", "str"),
            "network_id": ("networkId", "str"),
            "mac": ("mac", "str"),
            "lan_ip": ("lanIp", "str"),
            "imei": ("imei", "str"),
            "firmware": ("firmware", "str"),
            "tags": ("tags", "json"),
            "address": ("address", "str"),
            "latitude": ("lat", "float"),
            "longitude": ("lng", "float"),
            "notes": ("notes", "str"),
            "details": ("details", "json"),
            "configuration_updated_at": ("configurationUpdatedAt", "datetime"),
            "conversion_status": ("conversion.status", "str"),
        },
    },
    "device_availabilities": {
        "requires": "organizations",
        "columns": {
            **_ORGANIZATION,
            "serial": ("serial", "str"),
            "name": ("name", "str"),
            "mac": ("mac", "str"),
            "product_type": ("productType", "str"),
            "network_id": ("network.id", "str"),
            "status": ("status", "str"),
            "tags": ("tags", "json"),
        },
    },
    "admins": {
        "requires": "organizations",
        "columns": {
            **_ORGANIZATION,
            "id": ("id", "str"),
            "name": ("name", "str"),
            "email": ("email", "str"),
            "org_access": ("orgAccess", "str"),
            "account_status": ("accountStatus", "str"),
            "two_factor_auth_enabled": ("twoFactorAuthEnabled", "bool"),
            "has_api_key": ("hasApiKey", "bool"),
            "authentication_method": ("authenticationMethod", "str"),
            "last_active": ("lastActive", "datetime"),
            "tags": ("tags", "json"),
            "networks": ("networks", "json"),
        },
    },
    "login_security": {
        "requires": "organizations",
        "columns": {
            **_ORGANIZATION,
            "enforce_password_expiration": ("enforcePasswordExpiration", "bool"),
            "password_expiration_days": ("passwordExpirationDays", "int"),
            "enforce_different_passwords": ("enforceDifferentPasswords", "bool"),
            "num_different_passwords": ("numDifferentPasswords", "int"),
            "enforce_strong_passwords": ("enforceStrongPasswords", "bool"),
            "minimum_password_length": ("minimumPasswordLength", "int"),
            "enforce_account_lockout": ("enforceAccountLockout", "bool"),
            "account_lockout_attempts": ("accountLockoutAttempts", "int"),
            "enforce_idle_timeout": ("enforceIdleTimeout", "bool"),
            "idle_timeout_minutes": ("idleTimeoutMinutes", "int"),
            "enforce_two_factor_auth": ("enforceTwoFactorAuth", "bool"),
            "enforce_login_ip_ranges": ("enforceLoginIpRanges", "bool"),
            "login_ip_ranges": ("loginIpRanges", "json"),
            "api_key_ip_restrictions_enabled": (
                "apiAuthentication.ipRestrictionsForKeys.enabled",
                "bool",
            ),
            "api_key_ip_restriction_ranges": (
                "apiAuthentication.ipRestrictionsForKeys.ranges",
                "json",
            ),
            "enforce_locked_ip_sessions": ("enforceLockedIpSessions", "bool"),
        },
    },
    "firmware_upgrades": {
        "requires": "organizations",
        "columns": {
            **_ORGANIZATION,
            "upgrade_id": ("upgradeId", "str"),
            "upgrade_batch_id": ("upgradeBatchId", "str"),
            "network_id": ("network.id", "str"),
            "network_name": ("network.name", "str"),
            "product_type": ("productTypes", "str"),
            "status": ("status", "str"),
            "scheduled_at": ("time", "datetime"),
            "completed_at": ("completedAt", "datetime"),
            **_version("to_version", "toVersion"),
            **_version("from_version", "fromVersion"),
        },
    },
    "appliance_firewall_rules": {
        "requires": "networks",
        "columns": {
            **_NETWORK,
            # Rules are evaluated in order; the API has no rule id.
            "rule_number": ("_rule_number", "int"),
            "comment": ("comment", "str"),
            "policy": ("policy", "str"),
            "protocol": ("protocol", "str"),
            "source_port": ("srcPort", "str"),
            "source_cidr": ("srcCidr", "str"),
            "destination_port": ("destPort", "str"),
            "destination_cidr": ("destCidr", "str"),
            "syslog_enabled": ("syslogEnabled", "bool"),
        },
    },
    "wireless_ssids": {
        "requires": "networks",
        "columns": {
            **_NETWORK,
            "number": ("number", "int"),
            "name": ("name", "str"),
            "enabled": ("enabled", "bool"),
            "visible": ("visible", "bool"),
            "auth_mode": ("authMode", "str"),
            "encryption_mode": ("encryptionMode", "str"),
            "wpa_encryption_mode": ("wpaEncryptionMode", "str"),
            "splash_page": ("splashPage", "str"),
            "ssid_admin_accessible": ("ssidAdminAccessible", "bool"),
            "ip_assignment_mode": ("ipAssignmentMode", "str"),
            "lan_isolation_enabled": ("lanIsolationEnabled", "bool"),
            "mandatory_dhcp_enabled": ("mandatoryDhcpEnabled", "bool"),
            "use_vlan_tagging": ("useVlanTagging", "bool"),
            "default_vlan_id": ("defaultVlanId", "int"),
            "management_frame_protection_enabled": ("dot11w.enabled", "bool"),
            "management_frame_protection_required": ("dot11w.required", "bool"),
            "fast_roaming_enabled": ("dot11r.enabled", "bool"),
            "radius_enabled": ("radiusEnabled", "bool"),
            "radius_accounting_enabled": ("radiusAccountingEnabled", "bool"),
            "radius_servers": ("radiusServers", "json"),
            "radius_accounting_servers": ("radiusAccountingServers", "json"),
            "radius_failover_policy": ("radiusFailoverPolicy", "str"),
            "walled_garden_enabled": ("walledGardenEnabled", "bool"),
            "walled_garden_ranges": ("walledGardenRanges", "json"),
            "adult_content_filtering_enabled": (
                "adultContentFilteringEnabled",
                "bool",
            ),
            "band_selection": ("bandSelection", "str"),
            "min_bitrate": ("minBitrate", "float"),
            "available_on_all_aps": ("availableOnAllAps", "bool"),
            "availability_tags": ("availabilityTags", "json"),
        },
    },
    "appliance_intrusion": {
        "requires": "networks",
        "columns": {
            **_NETWORK,
            "mode": ("mode", "str"),
            "ids_rulesets": ("idsRulesets", "str"),
            "policy_id": ("policy.id", "str"),
            "policy_name": ("policy.name", "str"),
            "protected_networks_use_default": ("protectedNetworks.useDefault", "bool"),
            "protected_networks_included_cidr": (
                "protectedNetworks.includedCidr",
                "json",
            ),
            "protected_networks_excluded_cidr": (
                "protectedNetworks.excludedCidr",
                "json",
            ),
            "error": ("_error", "str"),
        },
    },
    "appliance_malware": {
        "requires": "networks",
        "columns": {
            **_NETWORK,
            "mode": ("mode", "str"),
            "allowed_urls": ("allowedUrls", "json"),
            "allowed_files": ("allowedFiles", "json"),
            "error": ("_error", "str"),
        },
    },
}
