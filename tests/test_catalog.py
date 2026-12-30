from pathlib import Path

import pytest

from posture import catalog, runnable_sources

_CREDENTIALS_DIR = Path(__file__).parent.parent / "docs" / "credentials"


def test_catalog_lists_all_registered_sources() -> None:
    result = catalog()

    assert set(result) == {
        "aikido",
        "alphaess",
        "appomni",
        "azure_entra",
        "bigfix",
        "cloudflare",
        "cortex_cloud",
        "crowdstrike",
        "crowdstrike_cspm",
        "crowdstrike_identity",
        "cve_db",
        "cyberark",
        "defender_for_cloud",
        "dependency_track",
        "dnsimple",
        "docker",
        "drata",
        "duo",
        "endoflife",
        "gcp_security_command_center",
        "github",
        "google_workspace",
        "healthchecks",
        "http",
        "intune",
        "jamf",
        "jfrog",
        "jira",
        "kandji",
        "knowbe4",
        "macadmins",
        "mailgun",
        "meraki",
        "mde",
        "miro",
        "nullify",
        "obsidian",
        "okta",
        "phriendly_phishing",
        "plerion",
        "precise",
        "proofpoint_sat",
        "qualys",
        "rapid7_insightvm",
        "recorded_future",
        "runzero",
        "sailpoint",
        "salesforce",
        "securityscorecard",
        "select_star",
        "sentinelone",
        "servicenow",
        "slack",
        "snyk",
        "sonarcloud",
        "teams",
        "tenableio",
        "tenablesc",
        "trello",
        "upguard",
        "uptimerobot",
        "vanta",
        "whistic",
        "wiz",
        "workspaceone",
    }


def test_catalog_reports_required_config_as_constructor_key_to_env_var() -> None:
    result = catalog()

    assert result["crowdstrike"]["required_config"] == {
        "client_id": "CROWDSTRIKE_CLIENT_ID",
        "client_secret": "CROWDSTRIKE_CLIENT_SECRET",
    }
    assert result["knowbe4"]["required_config"] == {
        "token": "KNOWBE4_TOKEN",
    }
    assert result["tenableio"]["required_config"] == {
        "access_key": "TENABLEIO_ACCESS_KEY",
        "secret_key": "TENABLEIO_SECRET_KEY",
    }


def test_catalog_lists_resources_with_derived_and_columns() -> None:
    result = catalog()

    crowdstrike_resources = result["crowdstrike"]["resources"]
    assert crowdstrike_resources["hosts"]["derived_from"] is None
    assert "device_id" in crowdstrike_resources["hosts"]["columns"]
    assert (
        crowdstrike_resources["vulnerability_remediations"]["derived_from"]
        == "vulnerabilities"
    )

    assert result["tenableio"]["resources"]["assets"]["columns"] == [
        "asset_id",
        "hostname",
        "fqdn",
        "ipv4",
        "ipv6",
        "mac_address",
        "operating_system",
        "network_name",
        "has_agent",
        "agent_uuid",
        "first_seen",
        "last_seen",
        "sources",
    ]


def test_catalog_reports_display_name() -> None:
    result = catalog()

    # Explicit display_name set on the collector.
    assert result["mde"]["display_name"] == "Microsoft Defender for Endpoint"
    assert result["crowdstrike"]["display_name"] == "CrowdStrike"


def test_catalog_requires_no_credentials_or_network() -> None:
    # No CCM(...) call, no env vars set — catalog() must never instantiate
    # a collector or touch the network.
    result = catalog()
    assert result["knowbe4"]["required_config"]["token"] == "KNOWBE4_TOKEN"


def test_every_registered_source_has_a_credentials_doc() -> None:
    # docs/contributing-credentials.md requires a
    # hand-written docs/credentials/<source>.md for every collector — this
    # is what actually enforces that, rather than relying on remembering to
    # write one each time a collector is added.
    missing = [
        name for name in catalog() if not (_CREDENTIALS_DIR / f"{name}.md").exists()
    ]
    assert not missing, f"Missing docs/credentials/<source>.md for: {missing}"


def test_runnable_sources_excludes_source_missing_env_vars(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("KNOWBE4_TOKEN", raising=False)

    assert "knowbe4" not in runnable_sources()


def test_runnable_sources_includes_source_with_all_env_vars_set(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("KNOWBE4_TOKEN", "dummy")

    assert "knowbe4" in runnable_sources()


def test_runnable_sources_requires_every_required_env_var(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CROWDSTRIKE_CLIENT_ID", "dummy")
    monkeypatch.delenv("CROWDSTRIKE_CLIENT_SECRET", raising=False)

    assert "crowdstrike" not in runnable_sources()


def test_runnable_sources_includes_no_auth_source() -> None:
    # endoflife has no required_config at all — always runnable.
    assert "endoflife" in runnable_sources()


def test_catalog_filter_runnable_matches_runnable_sources() -> None:
    assert catalog(filter="runnable") == runnable_sources()


def test_catalog_filter_environment_excludes_no_auth_source() -> None:
    # A no-auth source is never "environment-driven" — filter="environment"
    # is the lever a cycle-through-all caller uses to deliberately skip it.
    assert "endoflife" not in catalog(filter="environment")


def test_catalog_filter_environment_requires_env_vars_set(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("KNOWBE4_TOKEN", "dummy")
    monkeypatch.delenv("CROWDSTRIKE_CLIENT_ID", raising=False)
    monkeypatch.delenv("CROWDSTRIKE_CLIENT_SECRET", raising=False)

    result = catalog(filter="environment")

    assert "knowbe4" in result
    assert "crowdstrike" not in result


def test_http_declares_hosts_as_required_config() -> None:
    # HTTP_HOSTS is the scope/authorisation boundary for the http collector
    # (no vendor credential exists), so it is a required key, not optional.
    result = catalog()

    assert result["http"]["required_config"] == {"hosts": "HTTP_HOSTS"}
    assert "hosts" not in result["http"]["optional_config"]


def test_catalog_filter_environment_includes_http_only_when_hosts_set(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("HTTP_HOSTS", raising=False)
    assert "http" not in catalog(filter="environment")

    monkeypatch.setenv("HTTP_HOSTS", "https://example.com")
    assert "http" in catalog(filter="environment")


def test_catalog_none_filter_includes_everything() -> None:
    assert set(catalog()) == set(catalog(filter=None))


def test_catalog_rejects_unknown_filter() -> None:
    with pytest.raises(ValueError, match="Unknown filter"):
        catalog(filter="bogus")
