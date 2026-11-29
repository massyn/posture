import json

import pytest
import responses
from responses import matchers

from posture import CCM
from posture.collectors import jfrog
from posture.exceptions import IncompleteCollection

BASE = "https://acme.jfrog.io"
CONFIG = {"endpoint": "acme.jfrog.io/", "token": "tok"}


@pytest.fixture
def small_pages(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(jfrog, "_VIOLATIONS_PAGE_SIZE", 2)
    monkeypatch.setattr(jfrog, "_AQL_PAGE_SIZE", 2)
    monkeypatch.setattr(jfrog, "_CATALOG_PAGE_SIZE", 2)


def _violation(issue_id: str) -> dict:
    return {"issue_id": issue_id, "created": "2026-11-29T23:09:21Z", "severity": "High"}


@responses.activate
def test_violations_page_number_pagination(small_pages: None) -> None:
    for page, violations in ((1, ["A", "B"]), (2, ["C"])):
        responses.add(
            responses.POST,
            f"{BASE}/xray/api/v1/violations",
            match=[
                matchers.json_params_matcher(
                    {
                        "filters": {"min_severity": "High"},
                        "pagination": {
                            "order_by": "created",
                            "direction": "asc",
                            "limit": 2,
                            "offset": page,
                        },
                    }
                )
            ],
            json={
                "total_violations": 3,
                "violations": [_violation(i) for i in violations],
            },
        )

    ccm = CCM("jfrog", CONFIG)
    df = ccm.collect("xray_violations", filters={"min_severity": "High"})

    assert list(df["issue_id"]) == ["A", "B", "C"]
    assert ccm.report("xray_violations")["pages"] == 2
    assert responses.calls[0].request.headers["Authorization"] == "Bearer tok"


@responses.activate
def test_violations_stop_on_exact_multiple_without_extra_request(
    small_pages: None,
) -> None:
    responses.add(
        responses.POST,
        f"{BASE}/xray/api/v1/violations",
        json={"total_violations": 2, "violations": [_violation("A"), _violation("B")]},
    )

    df = CCM("jfrog", CONFIG).collect("xray_violations")

    assert len(df) == 2
    assert len(responses.calls) == 1


@responses.activate
def test_repositories_fan_out_redacts_secrets_and_skips_vanished_repo() -> None:
    responses.add(
        responses.GET,
        f"{BASE}/artifactory/api/repositories",
        json=[
            {"key": "libs", "type": "REMOTE", "url": "https://remote.example.com"},
            {"key": "gone", "type": "LOCAL", "url": "https://acme.jfrog.io/gone"},
        ],
    )
    responses.add(
        responses.GET,
        f"{BASE}/artifactory/api/repositories/libs",
        json={
            "key": "libs",
            "rclass": "remote",
            "packageType": "maven",
            "xrayIndex": True,
            "username": "svc",
            "password": "hunter2",
            "nested": {"apiKey": "k", "keep": "visible"},
        },
    )
    responses.add(
        responses.GET, f"{BASE}/artifactory/api/repositories/gone", status=404
    )

    df = CCM("jfrog", CONFIG).collect("artifactory_repositories")

    assert list(df["repo_key"]) == ["libs"]
    assert df.loc[0, "url"] == "https://remote.example.com"
    assert bool(df.loc[0, "xray_index"]) is True
    config = json.loads(df.loc[0, "config"])
    assert config["password"] == "***"
    assert config["nested"] == {"apiKey": "***", "keep": "visible"}
    assert config["username"] == "svc"
    assert "hunter2" not in df.loc[0, "config"]


@responses.activate
def test_user_names_are_url_quoted() -> None:
    responses.add(
        responses.GET,
        f"{BASE}/artifactory/api/security/users",
        json=[{"name": "a b@example.com"}],
    )
    responses.add(
        responses.GET,
        f"{BASE}/artifactory/api/security/users/a%20b%40example.com",
        json={"name": "a b@example.com", "admin": True, "status": "enabled"},
    )

    df = CCM("jfrog", CONFIG).collect("artifactory_users")

    assert df.loc[0, "name"] == "a b@example.com"
    assert bool(df.loc[0, "admin"]) is True


@responses.activate
def test_artifacts_aql_offset_pagination(small_pages: None) -> None:

    def aql_page(offset: int):
        def match(request):
            body = request.body
            ok = (
                body.startswith(
                    'items.find({"type": "file", "repo": {"$in": ["libs"]}})'
                )
                and body.endswith(f".offset({offset}).limit(2)")
                and '.sort({"$asc":["repo","path","name"]})' in body
            )
            return ok, f"unexpected AQL: {body}"

        return match

    for offset, names in ((0, ["a", "b"]), (2, ["c"])):
        responses.add(
            responses.POST,
            f"{BASE}/artifactory/api/search/aql",
            match=[aql_page(offset)],
            json={"results": [{"repo": "libs", "name": n, "size": 1} for n in names]},
        )

    df = CCM("jfrog", CONFIG).collect("artifactory_artifacts", repos=["libs"])

    assert list(df["name"]) == ["a", "b", "c"]


@responses.activate
def test_catalog_follows_cursor_until_no_next_page(small_pages: None) -> None:
    def page(names: list[str], cursor: str | None) -> dict:
        return {
            "data": {
                "customCatalogLabels": {
                    "searchLabels": {
                        "edges": [{"node": {"name": n}} for n in names],
                        "pageInfo": {
                            "hasNextPage": cursor is not None,
                            "endCursor": cursor,
                        },
                    }
                }
            }
        }

    responses.add(
        responses.POST,
        f"{BASE}/catalog/api/v1/custom/graphql",
        json=page(["x", "y"], "c1"),
    )
    responses.add(
        responses.POST, f"{BASE}/catalog/api/v1/custom/graphql", json=page(["z"], None)
    )

    df = CCM("jfrog", CONFIG).collect("catalog_labels")

    assert list(df["name"]) == ["x", "y", "z"]
    second = json.loads(responses.calls[1].request.body)
    assert second["variables"] == {"first": 2, "after": "c1"}


@responses.activate
def test_catalog_graphql_errors_are_raised() -> None:
    responses.add(
        responses.POST,
        f"{BASE}/catalog/api/v1/custom/graphql",
        json={"errors": [{"message": "Catalog is not enabled"}], "data": None},
    )

    ccm = CCM("jfrog", CONFIG)
    with pytest.raises(IncompleteCollection, match="Catalog is not enabled"):
        ccm.collect("catalog_packages")


@responses.activate
def test_forbidden_service_fails_only_its_own_resource() -> None:
    responses.add(responses.GET, f"{BASE}/xray/api/v2/watches", status=403, body="no")
    responses.add(responses.GET, f"{BASE}/access/api/v1/projects", json=[])

    ccm = CCM("jfrog", CONFIG)
    with pytest.raises(IncompleteCollection, match="403 Forbidden"):
        ccm.collect("xray_watches")
    assert len(ccm.collect("access_projects")) == 0


def test_storage_info_explodes_repository_summary_with_account_wide_fields() -> None:
    from posture.collectors._jfrog_manifest import MANIFEST
    from posture.parse import parse

    raw = [
        {
            "fileStoreSummary": {"storageType": "s3", "storageDirectory": "Cloud"},
            "repositoriesSummaryList": [
                {"repoKey": "libs", "filesCount": 3, "usedSpaceInBytes": 10},
                {"repoKey": "TOTAL", "filesCount": 3, "usedSpaceInBytes": 10},
            ],
        }
    ]

    df = parse(raw, MANIFEST["artifactory_storage_info"], resource="storage")

    assert list(df["repo_key"]) == ["libs", "TOTAL"]
    assert list(df["storage_type"]) == ["s3", "s3"]
    assert df.loc[0, "used_space_bytes"] == 10
