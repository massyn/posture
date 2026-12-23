import logging

import pytest
import responses
from responses import matchers

from posture import CCM
from posture.collectors.mailgun import MANIFEST
from posture.exceptions import IncompleteCollection
from posture.parse import parse

BASE = "https://api.mailgun.net"
CONFIG = {"api_key": "not-a-real-key"}


def _domain(name: str, **overrides) -> dict:
    return {
        "id": f"id-{name}",
        "name": name,
        "state": "active",
        "type": "custom",
        "created_at": "Tue, 10 Mar 2026 01:02:03 GMT",
        "is_disabled": False,
        "require_tls": True,
        "skip_verification": False,
        "spam_action": "disabled",
        "message_ttl": 259200,
        "encrypt_incoming_message": False,
        "use_automatic_sender_security": True,
        "wildcard": False,
        "smtp_login": f"postmaster@{name}",
        "web_prefix": "email",
        "web_scheme": "https",
    } | overrides


def _tracking(scheme: str = "https") -> dict:
    return {
        "tracking": {
            "open": {"active": True, "place_at_the_top": False},
            "click": {"active": False},
            "unsubscribe": {"active": False, "html_footer": "x", "text_footer": "y"},
            "web_scheme": scheme,
        }
    }


def _domains(*names: str) -> dict:
    return {"items": [_domain(n) for n in names], "total_count": len(names)}


@responses.activate
def test_requests_use_basic_auth_with_the_api_user() -> None:
    responses.add(responses.GET, f"{BASE}/v4/domains", json=_domains("a.example.com"))

    CCM("mailgun", CONFIG).collect("domains")

    request = responses.calls[0].request
    assert request.headers["Authorization"].startswith("Basic ")
    # "api:not-a-real-key", base64 encoded
    assert request.headers["Authorization"] == "Basic YXBpOm5vdC1hLXJlYWwta2V5"


@responses.activate
def test_domains_have_one_row_each_with_the_settings() -> None:
    responses.add(
        responses.GET,
        f"{BASE}/v4/domains",
        json={
            "items": [
                _domain("a.example.com"),
                _domain("b.example.com", require_tls=False),
            ],
            "total_count": 2,
        },
    )

    df = CCM("mailgun", CONFIG).collect("domains").set_index("name")

    assert sorted(df.index) == ["a.example.com", "b.example.com"]
    assert bool(df.loc["a.example.com", "require_tls"]) is True
    assert bool(df.loc["b.example.com", "require_tls"]) is False
    assert df.loc["a.example.com", "message_ttl"] == 259200
    assert df["created_at"].dtype == "datetime64[us, UTC]"


@responses.activate
def test_domains_page_by_skip_until_total_count_is_reached() -> None:
    first = {"items": [_domain("a.example.com")], "total_count": 2}
    second = {"items": [_domain("b.example.com")], "total_count": 2}
    for skip, body in (("0", first), ("1", second)):
        responses.add(
            responses.GET,
            f"{BASE}/v4/domains",
            json=body,
            match=[matchers.query_param_matcher({"limit": "100", "skip": skip})],
        )

    df = CCM("mailgun", CONFIG).collect("domains")

    assert sorted(df["name"]) == ["a.example.com", "b.example.com"]


@responses.activate
def test_tracking_has_one_row_per_domain() -> None:
    responses.add(
        responses.GET,
        f"{BASE}/v4/domains",
        json=_domains("a.example.com", "b.example.com"),
    )
    responses.add(
        responses.GET, f"{BASE}/v3/domains/a.example.com/tracking", json=_tracking()
    )
    responses.add(
        responses.GET,
        f"{BASE}/v3/domains/b.example.com/tracking",
        json=_tracking("http"),
    )

    df = CCM("mailgun", CONFIG).collect("domain_tracking").set_index("domain")

    assert bool(df.loc["a.example.com", "open_active"]) is True
    assert bool(df.loc["a.example.com", "click_active"]) is False
    assert df.loc["b.example.com", "web_scheme"] == "http"
    assert "html_footer" not in df.columns


@responses.activate
def test_a_domain_deleted_after_the_list_is_skipped() -> None:
    responses.add(
        responses.GET,
        f"{BASE}/v4/domains",
        json=_domains("a.example.com", "b.example.com"),
    )
    responses.add(
        responses.GET, f"{BASE}/v3/domains/a.example.com/tracking", json=_tracking()
    )
    responses.add(
        responses.GET, f"{BASE}/v3/domains/b.example.com/tracking", status=404
    )

    df = CCM("mailgun", CONFIG).collect("domain_tracking")

    assert list(df["domain"]) == ["a.example.com"]


@responses.activate
def test_dkim_keys_follow_next_and_stop_on_an_empty_page() -> None:
    key = {
        "signing_domain": "a.example.com",
        "selector": "s1",
        "dns_record": {"name": "s1._domainkey.a.example.com", "record_type": "TXT"},
    }
    page_two = {"signing_domain": "b.example.com", "selector": "s2", "dns_record": {}}
    next_url = f"{BASE}/v1/dkim/keys?page=next&limit=100"
    responses.add(
        responses.GET,
        f"{BASE}/v1/dkim/keys",
        json={"items": [key], "paging": {"next": next_url}},
        match=[matchers.query_param_matcher({"limit": "100"})],
    )
    responses.add(
        responses.GET,
        f"{BASE}/v1/dkim/keys",
        json={
            "items": [page_two],
            "paging": {"next": f"{BASE}/v1/dkim/keys?page=next2&limit=100"},
        },
        match=[matchers.query_param_matcher({"page": "next", "limit": "100"})],
    )
    responses.add(
        responses.GET,
        f"{BASE}/v1/dkim/keys",
        json={"items": [], "paging": {"next": next_url}},
        match=[matchers.query_param_matcher({"page": "next2", "limit": "100"})],
    )

    df = CCM("mailgun", CONFIG).collect("dkim_keys")

    assert list(df["selector"]) == ["s1", "s2"]
    assert df.loc[0, "dns_record"].startswith("{")


@responses.activate
def test_a_next_link_that_leaves_mailgun_is_refused() -> None:
    body = {
        "items": [{"signing_domain": "a", "selector": "s", "dns_record": {}}],
        "paging": {"next": "https://evil.example.com/steal"},
    }
    responses.add(responses.GET, f"{BASE}/v1/dkim/keys", json=body)
    ccm = CCM("mailgun", CONFIG)

    with pytest.raises((ValueError, IncompleteCollection)):
        ccm.collect("dkim_keys")

    assert not any("evil.example.com" in c.request.url for c in responses.calls)


@responses.activate
def test_api_keys_users_and_ips_are_read_from_their_envelopes() -> None:
    responses.add(
        responses.GET,
        f"{BASE}/v1/keys",
        json={
            "total_count": 2,
            "items": [
                {
                    "id": "k1",
                    "description": "deploy",
                    "kind": "user",
                    "role": "admin",
                    "is_disabled": False,
                    "domain_name": None,
                    "user_name": None,
                    "requestor": "ops@example.com",
                    "created_at": "2026-01-02T03:04:05Z",
                    "updated_at": "2026-02-02T03:04:05Z",
                },
                {"id": "k2", "kind": "domain", "role": "sending", "is_disabled": True},
            ],
        },
    )
    responses.add(
        responses.GET,
        f"{BASE}/v5/users",
        json={
            "total": 1,
            "users": [
                {
                    "id": "u1",
                    "account_id": "acc",
                    "email": "ops@example.com",
                    "name": "Ops",
                    "role": "admin",
                    "is_master": True,
                    "is_disabled": False,
                    "activated": True,
                    "tfa_enabled": True,
                    "tfa_active": True,
                    "tfa_created_at": "2026-01-01T00:00:00Z",
                    "password_updated_at": "2026-01-01T00:00:00Z",
                    "opened_ip": "203.0.113.9",
                    "preferences": {"x": 1},
                }
            ],
        },
    )
    responses.add(
        responses.GET,
        f"{BASE}/v3/ips",
        json={
            "total_count": 1,
            "items": ["198.51.100.7"],
            "details": [
                {
                    "ip": "198.51.100.7",
                    "dedicated": False,
                    "enabled": True,
                    "is_on_warmup": False,
                }
            ],
        },
    )
    ccm = CCM("mailgun", CONFIG)

    keys = ccm.collect("api_keys")
    users = ccm.collect("users")
    ips = ccm.collect("ips")

    assert list(keys["role"]) == ["admin", "sending"]
    assert bool(keys.loc[1, "is_disabled"]) is True
    assert bool(users.loc[0, "tfa_enabled"]) is True
    assert "opened_ip" not in users.columns
    assert list(ips["ip"]) == ["198.51.100.7"]


@responses.activate
def test_the_eu_region_uses_the_eu_host() -> None:
    eu = "https://api.eu.mailgun.net"
    responses.add(responses.GET, f"{eu}/v4/domains", json=_domains("a.example.com"))

    CCM("mailgun", {**CONFIG, "region": "EU"}).collect("domains")

    assert responses.calls[0].request.url.startswith(eu)


def test_an_unknown_region_is_refused() -> None:
    with pytest.raises(ValueError, match="region"):
        CCM("mailgun", {**CONFIG, "region": "mars"})


@responses.activate
def test_a_permissions_failure_fails_fast_without_retrying() -> None:
    responses.add(responses.GET, f"{BASE}/v1/keys", status=403, json={"message": "no"})
    ccm = CCM("mailgun", CONFIG)

    with pytest.raises(IncompleteCollection):
        ccm.collect("api_keys")

    assert len(responses.calls) == 1


@responses.activate
def test_a_rate_limit_waits_then_retries(monkeypatch) -> None:
    waits: list[float] = []
    monkeypatch.setattr("posture.base.time.sleep", waits.append)
    responses.add(
        responses.GET, f"{BASE}/v1/keys", status=429, headers={"Retry-After": "7"}
    )
    responses.add(
        responses.GET, f"{BASE}/v1/keys", json={"items": [], "total_count": 0}
    )

    CCM("mailgun", CONFIG).collect("api_keys")

    assert waits
    assert 5 <= waits[0] <= 9  # 7 seconds, with the base class's jitter


@responses.activate
def test_the_key_never_appears_in_logs_or_the_repr(caplog) -> None:
    responses.add(responses.GET, f"{BASE}/v4/domains", json=_domains("a.example.com"))
    ccm = CCM("mailgun", CONFIG)

    with caplog.at_level(logging.DEBUG, logger="posture"):
        ccm.collect("domains")

    assert CONFIG["api_key"] not in caplog.text
    assert CONFIG["api_key"] not in repr(ccm)


def test_empty_results_keep_the_full_declared_columns() -> None:
    for resource, spec in MANIFEST.items():
        df = parse([], spec, resource=resource)

        assert df.empty
        assert list(df.columns) == list(spec["columns"])


@responses.activate
def test_a_server_error_waits_then_retries(monkeypatch) -> None:
    waits: list[float] = []
    monkeypatch.setattr("posture.base.time.sleep", waits.append)
    responses.add(responses.GET, f"{BASE}/v4/domains", status=500)
    responses.add(responses.GET, f"{BASE}/v4/domains", json=_domains("a.example.com"))

    df = CCM("mailgun", CONFIG).collect("domains")

    assert list(df["name"]) == ["a.example.com"]
    assert len(waits) == 1


@responses.activate
def test_a_persistent_server_error_fails_with_its_status(monkeypatch) -> None:
    monkeypatch.setattr("posture.base.time.sleep", lambda _: None)
    responses.add(responses.GET, f"{BASE}/v4/domains", status=500)

    with pytest.raises(IncompleteCollection, match=r"\(HTTP 500\)"):
        CCM("mailgun", CONFIG).collect("domains")

    assert len(responses.calls) == 11  # the first try and ten retries
