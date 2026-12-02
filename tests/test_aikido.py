import pytest
import responses
from responses import matchers

from posture import CCM
from posture.collectors import _aikido_manifest
from posture.exceptions import AuthenticationError

HOST = "https://app.aikido.dev"
API = f"{HOST}/api/public/v1"
CONFIG = {"client_id": "AIK_CLIENT_1", "secret_key": "s3cret"}


def _token() -> None:
    responses.add(
        responses.POST,
        f"{HOST}/api/oauth/token",
        json={"access_token": "tok", "token_type": "bearer", "expires_in": 3600},
    )


@responses.activate
def test_authenticates_with_basic_auth_and_sends_bearer_token() -> None:
    _token()
    responses.add(responses.GET, f"{API}/users", json=[{"id": 1, "active": 0}])

    df = CCM("aikido", CONFIG).collect("users")

    assert list(df["active"]) == [False]
    assert responses.calls[0].request.headers["Authorization"].startswith("Basic ")
    assert responses.calls[0].request.body == "grant_type=client_credentials"
    assert responses.calls[1].request.headers["Authorization"] == "Bearer tok"
    assert "page" not in responses.calls[1].request.params


@responses.activate
def test_rejected_credentials_raise_authentication_error() -> None:
    responses.add(
        responses.POST, f"{HOST}/api/oauth/token", status=400, json={"error": "x"}
    )

    ccm = CCM("aikido", CONFIG)

    with pytest.raises(AuthenticationError):
        ccm.collect("users")


def test_unknown_region_fails_at_construction() -> None:
    with pytest.raises(ValueError, match="region"):
        CCM("aikido", {**CONFIG, "region": "mars"})


@responses.activate
def test_region_selects_the_host() -> None:
    responses.add(
        responses.POST,
        "https://app.au.aikido.dev/api/oauth/token",
        json={"access_token": "tok", "expires_in": 3600},
    )
    responses.add(
        responses.GET, "https://app.au.aikido.dev/api/public/v1/teams", json=[]
    )

    CCM("aikido", {**CONFIG, "region": "AU"}).collect("teams")


@responses.activate
def test_issue_groups_follow_the_next_page_header(monkeypatch) -> None:
    _token()
    spec = _aikido_manifest.MANIFEST["issue_groups"]
    monkeypatch.setitem(spec, "page_size", 2)
    for page, body, has_next in (
        (0, [{"id": 1}, {"id": 2}], "true"),
        # A short page that is not the last one: the header decides.
        (1, [{"id": 3}], "true"),
        (2, [{"id": 4}], "false"),
    ):
        responses.add(
            responses.GET,
            f"{API}/open-issue-groups",
            match=[matchers.query_param_matcher({"page": str(page), "per_page": "2"})],
            json=body,
            headers={"X-Has-Next-Page": has_next},
        )

    ccm = CCM("aikido", CONFIG)
    df = ccm.collect("issue_groups")

    assert list(df["id"]) == ["1", "2", "3", "4"]
    assert ccm.report("issue_groups")["pages"] == 3


@responses.activate
def test_export_pages_end_on_a_short_page_and_kwargs_win(monkeypatch) -> None:
    _token()
    monkeypatch.setitem(_aikido_manifest.MANIFEST["issues"], "page_size", 2)
    for page, body in ((0, [{"id": 1}, {"id": 2}]), (1, [{"id": 3}])):
        responses.add(
            responses.GET,
            f"{API}/issues/export",
            match=[
                matchers.query_param_matcher(
                    {
                        "format": "json",
                        "filter_status": "open",
                        "page": str(page),
                        "per_page": "2",
                    }
                )
            ],
            json=body,
        )

    df = CCM("aikido", CONFIG).collect("issues", filter_status="open")

    assert list(df["id"]) == ["1", "2", "3"]


@responses.activate
def test_never_scanned_cloud_has_no_scan_date() -> None:
    _token()
    responses.add(
        responses.GET,
        f"{API}/clouds",
        json=[
            {"id": 1, "last_scanned_at": -1},
            {"id": 2, "last_scanned_at": 1720083163},
        ],
    )

    df = CCM("aikido", CONFIG).collect("clouds")

    assert df["last_scanned_at"].isna().tolist() == [True, False]
    assert df["last_scanned_at"].iloc[1].year == 2024


@responses.activate
def test_derived_table_of_an_empty_parent_has_columns_and_no_rows() -> None:
    _token()
    responses.add(responses.GET, f"{API}/teams", json=[])

    ccm = CCM("aikido", CONFIG)
    assert len(ccm.collect("teams")) == 0
    df = ccm.collect("team_responsibilities")

    assert len(df) == 0
    assert "team_id" in df.columns


@responses.activate
def test_derived_tables_explode_nested_lists() -> None:
    _token()
    responses.add(
        responses.GET,
        f"{API}/teams",
        json=[
            {
                "id": 7,
                "name": "core",
                "active": True,
                "responsibilities": [
                    {"id": 3, "type": "cloud", "included_paths": ["a/"]},
                    {"id": 4, "type": "domain", "included_paths": []},
                ],
            }
        ],
    )

    ccm = CCM("aikido", CONFIG)
    df = ccm.collect("team_responsibilities")

    assert list(df["team_id"]) == ["7", "7"]
    assert list(df["resource_type"]) == ["cloud", "domain"]
    assert df["included_paths"].iloc[0] == '["a/"]'
