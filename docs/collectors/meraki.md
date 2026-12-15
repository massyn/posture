# Cisco Meraki

For anyone collecting from Cisco Meraki: the configuration it needs and the columns of each table.

[Back to the index](index.md)

## Environment variables

| Config key | Environment variable |
| --- | --- |
| `api_key` | `MERAKI_API_KEY` |

### Optional

| Config key | Environment variable |
| --- | --- |
| `endpoint` | `MERAKI_ENDPOINT` |

## Example

```python
from posture import CCM

ccm = CCM("meraki")  # credentials from MERAKI_API_KEY
df = ccm.collect("admins")
df = ccm.collect("appliance_firewall_rules")
df = ccm.collect("appliance_intrusion")
df = ccm.collect("appliance_malware")
df = ccm.collect("device_availabilities")
df = ccm.collect("devices")
df = ccm.collect("firmware_upgrades")
df = ccm.collect("login_security")
df = ccm.collect("networks")
df = ccm.collect("organizations")
df = ccm.collect("wireless_ssids")
```

## Example: export every table to CSV

```python
from pathlib import Path

from posture import CCM

ccm = CCM("meraki")  # credentials from MERAKI_API_KEY

output_dir = Path("output")
output_dir.mkdir(exist_ok=True)

for table in ccm.tables():
    df = ccm.collect(table)
    df.to_csv(output_dir / f"{table}.csv", index=False)
```

## Tables

- [admins](#admins)
- [appliance_firewall_rules](#appliance_firewall_rules)
- [appliance_intrusion](#appliance_intrusion)
- [appliance_malware](#appliance_malware)
- [device_availabilities](#device_availabilities)
- [devices](#devices)
- [firmware_upgrades](#firmware_upgrades)
- [login_security](#login_security)
- [networks](#networks)
- [organizations](#organizations)
- [wireless_ssids](#wireless_ssids)

### admins

| Column | Type |
| --- | --- |
| `organization_id` | `str` |
| `organization_name` | `str` |
| `id` | `str` |
| `name` | `str` |
| `email` | `str` |
| `org_access` | `str` |
| `account_status` | `str` |
| `two_factor_auth_enabled` | `bool` |
| `has_api_key` | `bool` |
| `authentication_method` | `str` |
| `last_active` | `datetime` |
| `tags` | `json` |
| `networks` | `json` |

### appliance_firewall_rules

| Column | Type |
| --- | --- |
| `organization_id` | `str` |
| `organization_name` | `str` |
| `network_id` | `str` |
| `network_name` | `str` |
| `rule_number` | `int` |
| `comment` | `str` |
| `policy` | `str` |
| `protocol` | `str` |
| `source_port` | `str` |
| `source_cidr` | `str` |
| `destination_port` | `str` |
| `destination_cidr` | `str` |
| `syslog_enabled` | `bool` |

### appliance_intrusion

| Column | Type |
| --- | --- |
| `organization_id` | `str` |
| `organization_name` | `str` |
| `network_id` | `str` |
| `network_name` | `str` |
| `mode` | `str` |
| `ids_rulesets` | `str` |
| `policy_id` | `str` |
| `policy_name` | `str` |
| `protected_networks_use_default` | `bool` |
| `protected_networks_included_cidr` | `json` |
| `protected_networks_excluded_cidr` | `json` |
| `error` | `str` |

### appliance_malware

| Column | Type |
| --- | --- |
| `organization_id` | `str` |
| `organization_name` | `str` |
| `network_id` | `str` |
| `network_name` | `str` |
| `mode` | `str` |
| `allowed_urls` | `json` |
| `allowed_files` | `json` |
| `error` | `str` |

### device_availabilities

| Column | Type |
| --- | --- |
| `organization_id` | `str` |
| `organization_name` | `str` |
| `serial` | `str` |
| `name` | `str` |
| `mac` | `str` |
| `product_type` | `str` |
| `network_id` | `str` |
| `status` | `str` |
| `tags` | `json` |

### devices

| Column | Type |
| --- | --- |
| `organization_id` | `str` |
| `organization_name` | `str` |
| `serial` | `str` |
| `name` | `str` |
| `model` | `str` |
| `product_type` | `str` |
| `network_id` | `str` |
| `mac` | `str` |
| `lan_ip` | `str` |
| `imei` | `str` |
| `firmware` | `str` |
| `tags` | `json` |
| `address` | `str` |
| `latitude` | `float` |
| `longitude` | `float` |
| `notes` | `str` |
| `details` | `json` |
| `configuration_updated_at` | `datetime` |
| `conversion_status` | `str` |

### firmware_upgrades

| Column | Type |
| --- | --- |
| `organization_id` | `str` |
| `organization_name` | `str` |
| `upgrade_id` | `str` |
| `upgrade_batch_id` | `str` |
| `network_id` | `str` |
| `network_name` | `str` |
| `product_type` | `str` |
| `status` | `str` |
| `scheduled_at` | `datetime` |
| `completed_at` | `datetime` |
| `to_version_id` | `str` |
| `to_version_short_name` | `str` |
| `to_version_firmware` | `str` |
| `to_version_release_type` | `str` |
| `to_version_release_date` | `datetime` |
| `from_version_id` | `str` |
| `from_version_short_name` | `str` |
| `from_version_firmware` | `str` |
| `from_version_release_type` | `str` |
| `from_version_release_date` | `datetime` |

### login_security

| Column | Type |
| --- | --- |
| `organization_id` | `str` |
| `organization_name` | `str` |
| `enforce_password_expiration` | `bool` |
| `password_expiration_days` | `int` |
| `enforce_different_passwords` | `bool` |
| `num_different_passwords` | `int` |
| `enforce_strong_passwords` | `bool` |
| `minimum_password_length` | `int` |
| `enforce_account_lockout` | `bool` |
| `account_lockout_attempts` | `int` |
| `enforce_idle_timeout` | `bool` |
| `idle_timeout_minutes` | `int` |
| `enforce_two_factor_auth` | `bool` |
| `enforce_login_ip_ranges` | `bool` |
| `login_ip_ranges` | `json` |
| `api_key_ip_restrictions_enabled` | `bool` |
| `api_key_ip_restriction_ranges` | `json` |
| `enforce_locked_ip_sessions` | `bool` |

### networks

| Column | Type |
| --- | --- |
| `organization_id` | `str` |
| `organization_name` | `str` |
| `id` | `str` |
| `name` | `str` |
| `product_types` | `json` |
| `time_zone` | `str` |
| `tags` | `json` |
| `url` | `str` |
| `notes` | `str` |
| `is_bound_to_config_template` | `bool` |

### organizations

| Column | Type |
| --- | --- |
| `id` | `str` |
| `name` | `str` |
| `url` | `str` |
| `api_enabled` | `bool` |
| `licensing_model` | `str` |
| `cloud_region_name` | `str` |
| `cloud_region_host_name` | `str` |
| `management_details` | `json` |

### wireless_ssids

| Column | Type |
| --- | --- |
| `organization_id` | `str` |
| `organization_name` | `str` |
| `network_id` | `str` |
| `network_name` | `str` |
| `number` | `int` |
| `name` | `str` |
| `enabled` | `bool` |
| `visible` | `bool` |
| `auth_mode` | `str` |
| `encryption_mode` | `str` |
| `wpa_encryption_mode` | `str` |
| `splash_page` | `str` |
| `ssid_admin_accessible` | `bool` |
| `ip_assignment_mode` | `str` |
| `lan_isolation_enabled` | `bool` |
| `mandatory_dhcp_enabled` | `bool` |
| `use_vlan_tagging` | `bool` |
| `default_vlan_id` | `int` |
| `management_frame_protection_enabled` | `bool` |
| `management_frame_protection_required` | `bool` |
| `fast_roaming_enabled` | `bool` |
| `radius_enabled` | `bool` |
| `radius_accounting_enabled` | `bool` |
| `radius_servers` | `json` |
| `radius_accounting_servers` | `json` |
| `radius_failover_policy` | `str` |
| `walled_garden_enabled` | `bool` |
| `walled_garden_ranges` | `json` |
| `adult_content_filtering_enabled` | `bool` |
| `band_selection` | `str` |
| `min_bitrate` | `float` |
| `available_on_all_aps` | `bool` |
| `availability_tags` | `json` |

