import json
import logging
from pathlib import Path

import pytest
import responses
from responses import matchers

from posture import CCM
from posture.exceptions import AuthenticationError, IncompleteCollection

FIXTURES = Path(__file__).parent / "fixtures" / "docker"
HUB = "https://hub.docker.com"
LOGIN = f"{HUB}/v2/auth/token"
REPOS = f"{HUB}/v2/namespaces/acme-dev/repositories"
CONFIG = {"username": "acme-dev", "token": "dckr_pat_not-a-real-token"}
EMPTY_PAGE = {"count": 0, "next": None, "previous": None, "results": []}


def _fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text())


def _login() -> None:
    responses.add(responses.POST, LOGIN, json={"access_token": "jwt-1"})


def _add_repositories() -> None:
    _login()
    responses.add(responses.GET, REPOS, json=_fixture("repositories.json"))
    responses.add(responses.GET, f"{REPOS}/app-api", json=_fixture("repo_app_api.json"))
    responses.add(responses.GET, f"{REPOS}/app-web", json=_fixture("repo_app_web.json"))


def _add_tags() -> None:
    responses.add(
        responses.GET, f"{REPOS}/app-api/tags", json=_fixture("tags_app_api.json")
    )
    responses.add(responses.GET, f"{REPOS}/app-web/tags", json=EMPTY_PAGE)


@responses.activate
def test_login_exchanges_the_username_and_token_for_a_bearer_session() -> None:
    _add_repositories()

    CCM("docker", CONFIG).collect("repositories")

    login = responses.calls[0].request
    assert login.url == LOGIN
    assert json.loads(login.body) == {
        "identifier": "acme-dev",
        "secret": CONFIG["token"],
    }
    for call in responses.calls[1:]:
        assert call.request.headers["Authorization"] == "Bearer jwt-1"


@responses.activate
def test_repositories_have_one_row_each_with_the_detail_fields() -> None:
    _add_repositories()

    df = CCM("docker", CONFIG).collect("repositories").set_index("name")

    assert sorted(df.index) == ["app-api", "app-web"]
    assert bool(df.loc["app-api", "immutable_tags_enabled"]) is True
    assert df.loc["app-api", "immutable_tags_rules"] == '["^v[0-9]+$"]'
    assert bool(df.loc["app-web", "immutable_tags_enabled"]) is False
    assert bool(df.loc["app-api", "is_private"]) is True
    assert bool(df.loc["app-web", "is_private"]) is False
    assert df.loc["app-web", "collaborator_count"] == 2
    assert bool(df.loc["app-web", "permission_admin"]) is False


@responses.activate
def test_a_repository_deleted_after_the_list_is_skipped() -> None:
    _login()
    responses.add(responses.GET, REPOS, json=_fixture("repositories.json"))
    responses.add(responses.GET, f"{REPOS}/app-api", json=_fixture("repo_app_api.json"))
    responses.add(responses.GET, f"{REPOS}/app-web", status=404)

    df = CCM("docker", CONFIG).collect("repositories")

    assert list(df["name"]) == ["app-api"]


@responses.activate
def test_the_list_follows_next_until_it_is_null() -> None:
    _login()
    page_one = {
        "count": 2,
        "next": f"{REPOS}?page=2&page_size=100",
        "previous": None,
        "results": [{"name": "app-api"}],
    }
    page_two = {
        "count": 2,
        "next": None,
        "previous": f"{REPOS}?page=1&page_size=100",
        "results": [{"name": "app-web"}],
    }
    responses.add(
        responses.GET,
        REPOS,
        json=page_one,
        match=[matchers.query_param_matcher({"page_size": "100"})],
    )
    responses.add(
        responses.GET,
        REPOS,
        json=page_two,
        match=[matchers.query_param_matcher({"page": "2", "page_size": "100"})],
    )
    responses.add(responses.GET, f"{REPOS}/app-api", json=_fixture("repo_app_api.json"))
    responses.add(responses.GET, f"{REPOS}/app-web", json=_fixture("repo_app_web.json"))

    df = CCM("docker", CONFIG).collect("repositories")

    assert sorted(df["name"]) == ["app-api", "app-web"]


@responses.activate
def test_a_next_link_that_leaves_docker_hub_is_refused() -> None:
    _login()
    responses.add(
        responses.GET,
        REPOS,
        json={
            "count": 2,
            "next": "https://evil.example.com/v2/steal",
            "results": [{"name": "app-api"}],
        },
    )

    ccm = CCM("docker", CONFIG)
    with pytest.raises((ValueError, IncompleteCollection)):
        ccm.collect("repositories")

    assert not any("evil.example.com" in c.request.url for c in responses.calls)


@responses.activate
def test_namespace_overrides_the_username_in_every_url() -> None:
    _login()
    org = f"{HUB}/v2/namespaces/acme-org/repositories"
    responses.add(responses.GET, org, json={"count": 0, "next": None, "results": []})

    CCM("docker", {**CONFIG, "namespace": "acme-org"}).collect("repositories")

    assert responses.calls[1].request.url.startswith(org)


@responses.activate
def test_tags_have_one_row_per_tag_with_the_repository_name() -> None:
    _add_repositories()
    _add_tags()

    df = CCM("docker", CONFIG).collect("tags")

    assert list(df["name"]) == ["latest", "v1"]
    assert set(df["repository"]) == {"app-api"}
    assert df.loc[0, "repository_id"] == 555
    assert df["tag_last_pushed"].dtype == "datetime64[us, UTC]"
    assert df.loc[1, "tag_last_pulled"] is None or df["tag_last_pulled"].isna()[1]


@responses.activate
def test_tag_images_have_one_row_per_platform() -> None:
    _add_repositories()
    _add_tags()

    df = CCM("docker", CONFIG).collect("tag_images")

    assert len(df) == 3
    assert list(df["architecture"]) == ["amd64", "arm64", "amd64"]
    assert list(df["tag"]) == ["latest", "latest", "v1"]
    assert set(df["repository"]) == {"app-api"}
    assert df.loc[1, "variant"] == "v8"
    assert df.loc[0, "tag_digest"] == "sha256:" + "a" * 64


@responses.activate
def test_tags_are_fetched_for_every_repository_across_pages() -> None:
    _login()
    names = [f"repo-{n:02d}" for n in range(12)]
    responses.add(
        responses.GET,
        REPOS,
        json={"count": 12, "next": None, "results": [{"name": n} for n in names]},
    )
    for name in names:
        detail = _fixture("repo_app_api.json") | {"name": name}
        responses.add(responses.GET, f"{REPOS}/{name}", json=detail)
        responses.add(responses.GET, f"{REPOS}/{name}/tags", json=EMPTY_PAGE)

    df = CCM("docker", CONFIG).collect("tags")

    assert df.empty
    fetched = {c.request.url.split("?")[0] for c in responses.calls}
    assert all(f"{REPOS}/{name}/tags" in fetched for name in names)


@responses.activate
def test_an_expired_session_is_renewed_and_the_call_retried() -> None:
    responses.add(responses.POST, LOGIN, json={"access_token": "jwt-1"})
    responses.add(responses.POST, LOGIN, json={"access_token": "jwt-2"})
    responses.add(responses.GET, REPOS, status=401, json={"detail": "expired"})
    responses.add(responses.GET, REPOS, json=EMPTY_PAGE)

    CCM("docker", CONFIG).collect("repositories")

    logins = [c for c in responses.calls if c.request.url == LOGIN]
    assert len(logins) == 2
    assert "Authorization" not in logins[1].request.headers
    assert responses.calls[-1].request.headers["Authorization"] == "Bearer jwt-2"


@responses.activate
def test_a_rejected_login_raises_authentication_error() -> None:
    responses.add(responses.POST, LOGIN, status=401, json={"detail": "bad"})

    ccm = CCM("docker", CONFIG)
    with pytest.raises(AuthenticationError):
        ccm.collect("repositories")


@responses.activate
def test_a_permissions_failure_fails_fast_without_retrying() -> None:
    _login()
    responses.add(responses.GET, REPOS, status=403, json={"detail": "no"})

    ccm = CCM("docker", CONFIG)
    with pytest.raises(IncompleteCollection):
        ccm.collect("repositories")

    assert len(responses.calls) == 2  # the login and one refused request


@responses.activate
def test_a_rate_limit_waits_then_retries(monkeypatch) -> None:
    waits: list[float] = []
    monkeypatch.setattr("posture.base.time.sleep", waits.append)
    _login()
    responses.add(
        responses.GET,
        REPOS,
        status=429,
        headers={"Retry-After": "7"},
        json={"detail": "slow down"},
    )
    responses.add(responses.GET, REPOS, json=EMPTY_PAGE)

    CCM("docker", CONFIG).collect("repositories")

    assert waits
    assert 5 <= waits[0] <= 9  # 7 seconds, with the base class's jitter


@responses.activate
def test_the_token_never_appears_in_logs_or_the_repr(caplog) -> None:
    _add_repositories()
    _add_tags()
    ccm = CCM("docker", CONFIG)

    with caplog.at_level(logging.DEBUG, logger="posture"):
        ccm.collect("tag_images")

    assert CONFIG["token"] not in caplog.text
    assert "jwt-1" not in caplog.text
    assert CONFIG["token"] not in repr(ccm)
