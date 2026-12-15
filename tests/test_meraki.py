"""Meraki collector tests. Fixtures follow the API reference examples."""

import json
from pathlib import Path

import pytest
import requests
import responses

from posture import CCM, IncompleteCollection

_BASE = "https://api.meraki.com/api/v1"
_FIXTURES = Path(__file__).parent / "fixtures" / "meraki"


def _fixture(name: str) -> object:
    return json.loads((_FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def _add(path: str, body: object, **kwargs: object) -> None:
    responses.add(responses.GET, f"{_BASE}{path}", json=body, **kwargs)


def _ccm() -> object:
    return CCM("meraki", {"api_key": "key"})


@responses.activate
def test_devices_follows_link_header_and_skips_api_disabled_orgs() -> None:
    _add("/organizations", _fixture("organizations"))
    next_url = f"{_BASE}/organizations/1/devices?startingAfter=Q1"
    _add(
        "/organizations/1/devices",
        _fixture("devices"),
        headers={"Link": f"<{next_url}>; rel=next"},
    )
    _add("/organizations/1/devices", [{"serial": "Q2"}])

    df = _ccm().collect("devices", productTypes=["wireless"])

    assert list(df["serial"]) == ["Q234-ABCD-5678", "Q2"]
    assert list(df["organization_name"]) == ["Acme", "Acme"]
    assert str(df["configuration_updated_at"].dtype) == "datetime64[us, UTC]"
    device_calls = [c.request for c in responses.calls if "/devices" in c.request.url]
    assert "productTypes%5B%5D=wireless" in device_calls[0].url
    assert device_calls[0].headers["Authorization"] == "Bearer key"
    assert not any("/organizations/2/" in c.request.url for c in responses.calls)


@responses.activate
def test_firmware_upgrades_parses_non_iso_completion_time() -> None:
    _add("/organizations", _fixture("organizations"))
    _add("/organizations/1/firmware/upgrades", _fixture("firmware_upgrades"))

    df = _ccm().collect("firmware_upgrades")

    assert df.loc[0, "completed_at"].isoformat() == "2020-11-05T15:50:05+00:00"
    assert df.loc[0, "to_version_firmware"] == "wireless-11-2-1"


@responses.activate
def test_login_security_single_object_becomes_one_row() -> None:
    _add("/organizations", _fixture("organizations"))
    _add("/organizations/1/loginSecurity", _fixture("login_security"))

    df = _ccm().collect("login_security")

    assert len(df) == 1
    assert bool(df.loc[0, "enforce_two_factor_auth"]) is True
    assert bool(df.loc[0, "api_key_ip_restrictions_enabled"]) is False


@responses.activate
def test_firewall_rules_keep_order_and_only_query_appliance_networks() -> None:
    _add("/organizations", _fixture("organizations"))
    _add("/organizations/1/networks", _fixture("networks"))
    _add(
        "/networks/N_1/appliance/firewall/l3FirewallRules",
        _fixture("firewall_rules"),
    )

    df = _ccm().collect("appliance_firewall_rules")

    assert list(df["rule_number"]) == [1, 2]
    assert list(df["policy"]) == ["allow", "deny"]
    assert set(df["network_name"]) == {"Head office"}


@responses.activate
def test_wireless_ssids_never_expose_the_pre_shared_key() -> None:
    _add("/organizations", _fixture("organizations"))
    _add("/organizations/1/networks", _fixture("networks"))
    _add("/networks/N_2/wireless/ssids", _fixture("ssids"))

    df = _ccm().collect("wireless_ssids")

    assert df.loc[0, "auth_mode"] == "psk"
    assert "s3cret-psk" not in df.to_csv()


@responses.activate
def test_unlicensed_network_is_reported_in_error_column() -> None:
    _add("/organizations", _fixture("organizations"))
    _add("/organizations/1/networks", _fixture("networks"))
    _add(
        "/networks/N_1/appliance/security/intrusion",
        {"errors": ["Intrusion detection is not supported"]},
        status=400,
    )

    df = _ccm().collect("appliance_intrusion")

    assert len(df) == 1
    assert df.loc[0, "network_id"] == "N_1"
    assert "not supported" in df.loc[0, "error"]
    assert df["mode"].isna().all()


@responses.activate
def test_bad_request_fails_unlicensed_independent_resources() -> None:
    _add("/organizations", _fixture("organizations"))
    _add("/organizations/1/networks", _fixture("networks"))
    _add("/networks/N_2/wireless/ssids", {"errors": ["nope"]}, status=400)

    ccm = _ccm()
    with pytest.raises(IncompleteCollection, match="nope"):
        ccm.collect("wireless_ssids")


@responses.activate
def test_pagination_link_to_untrusted_host_is_refused() -> None:
    _add(
        "/organizations",
        _fixture("organizations"),
        headers={"Link": "<https://evil.example.com/next>; rel=next"},
    )

    ccm = _ccm()
    with pytest.raises(IncompleteCollection, match="untrusted host"):
        ccm.collect("organizations")


@pytest.mark.parametrize(
    ("target", "kept"),
    [
        ("https://n123.meraki.com/api/v1/organizations", True),
        ("https://api.meraki.cn/api/v1/organizations", True),
        ("https://meraki.com.evil.example/api/v1/organizations", False),
        ("http://n123.meraki.com/api/v1/organizations", False),
    ],
)
def test_api_key_survives_redirects_to_meraki_hosts_only(
    target: str, kept: bool
) -> None:
    session = _ccm()._session
    original = requests.Request("GET", f"{_BASE}/organizations").prepare()
    response = requests.Response()
    response.request = original
    redirected = original.copy()
    redirected.url = target
    redirected.headers["Authorization"] = "Bearer key"

    session.rebuild_auth(redirected, response)

    assert ("Authorization" in redirected.headers) is kept


@pytest.mark.parametrize(
    "endpoint",
    ["api.meraki.cn", "https://api.meraki.cn/", "https://api.meraki.cn/api/v1"],
)
def test_endpoint_is_normalised(endpoint: str) -> None:
    ccm = CCM("meraki", {"api_key": "key", "endpoint": endpoint})

    assert ccm._base_url == "https://api.meraki.cn/api/v1"
