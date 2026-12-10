"""Wiz ``sbom_artifacts`` resource: pagination, flattening and typed columns."""

from __future__ import annotations

import pandas as pd
import responses

from posture import CCM

ENDPOINT = "https://api.us36.app.wiz.io/graphql"
TOKEN_URL = "https://auth.app.wiz.io/oauth/token"


def _artifact(artifact_id: str, name: str, *, workstation: bool = True) -> dict:
    asset = {
        "__typename": (
            "SBOMArtifactAssetWorkstation"
            if workstation
            else "SBOMArtifactAssetVirtualMachine"
        ),
        "id": f"asset-{artifact_id}",
        "name": "dev-mac",
        "cloudPlatform": None,
        "nativeType": "workstation",
        "type": "WORKSTATION",
        "owningApplicationServices": [{"id": "svc-1", "displayName": "posture"}],
    }
    if not workstation:
        asset.update(
            {
                "cloudPlatform": "AWS",
                "region": "ap-southeast-2",
                "status": "ACTIVE",
                "tags": [{"key": "env", "value": "prod"}],
            }
        )
        asset.pop("owningApplicationServices")
    return {
        "id": artifact_id,
        "name": name,
        "version": "1.0.0",
        "architecture": None,
        "purl": f"pkg:pypi/{name}@1.0.0",
        "openSourceLink": None,
        "isVersionUnpinned": False,
        "firstSeenAt": "2026-12-09T23:18:03.691648Z",
        "lastSeenAt": "2026-12-10T01:00:00Z",
        "updatedAt": "2026-12-10T01:00:00Z",
        "deletedAt": None,
        "type": {
            "group": "CODE_LIBRARY",
            "codeLibraryLanguage": "PYTHON",
            "osPackageManager": None,
            "hostedTechnology": None,
            "plugin": None,
            "custom": None,
            "ciComponent": None,
            "ide": None,
        },
        "evidence": [
            {"filePath": "/repo/requirements.txt", "validatedInRuntime": False}
        ],
        "dependencyTypes": ["DIRECT"],
        "validatedInRuntime": False,
        "validatedInRuntimeSource": [],
        "usedInCodeResult": "UNKNOWN",
        "licenses": [{"id": "lic-1", "name": "MIT", "categories": []}],
        "asset": asset,
    }


def _page(nodes: list[dict], *, has_next: bool, cursor: str | None) -> dict:
    return {
        "data": {
            "sbomArtifacts": {
                "nodes": nodes,
                "pageInfo": {"hasNextPage": has_next, "endCursor": cursor},
            }
        }
    }


def _ccm() -> CCM:
    return CCM(
        "wiz",
        {
            "client_id": "id",
            "client_secret": "secret",
            "api_endpoint": ENDPOINT,
        },
    )


def _add_token() -> None:
    responses.add(
        responses.POST,
        TOKEN_URL,
        json={"access_token": "tok", "expires_in": 3600},
        status=200,
    )


@responses.activate
def test_sbom_artifacts_follows_cursor_across_pages() -> None:
    _add_token()
    responses.add(
        responses.POST,
        ENDPOINT,
        json=_page([_artifact("a1", "requests")], has_next=True, cursor="c1"),
        status=200,
    )
    responses.add(
        responses.POST,
        ENDPOINT,
        json=_page([_artifact("a2", "urllib3")], has_next=False, cursor=None),
        status=200,
    )

    df = _ccm().collect("sbom_artifacts")

    assert list(df["id"]) == ["a1", "a2"]
    assert len(responses.calls) == 3  # token + two pages
    second_body = responses.calls[2].request.body
    assert b'"after": "c1"' in second_body or b'"after":"c1"' in second_body


@responses.activate
def test_sbom_artifacts_flattens_workstation_and_cloud_assets() -> None:
    _add_token()
    responses.add(
        responses.POST,
        ENDPOINT,
        json=_page(
            [
                _artifact("a1", "requests"),
                _artifact("a2", "pyyaml", workstation=False),
            ],
            has_next=False,
            cursor=None,
        ),
        status=200,
    )

    df = _ccm().collect("sbom_artifacts")
    dev, cloud = df.iloc[0], df.iloc[1]

    assert dev["artifact_type_group"] == "CODE_LIBRARY"
    assert dev["asset_kind"] == "SBOMArtifactAssetWorkstation"
    assert dev["asset_type"] == "WORKSTATION"
    assert pd.isna(dev["asset_region"])
    assert cloud["asset_kind"] == "SBOMArtifactAssetVirtualMachine"
    assert cloud["asset_region"] == "ap-southeast-2"
    assert cloud["asset_status"] == "ACTIVE"


@responses.activate
def test_sbom_artifacts_types_and_nested_json() -> None:
    _add_token()
    responses.add(
        responses.POST,
        ENDPOINT,
        json=_page([_artifact("a1", "requests")], has_next=False, cursor=None),
        status=200,
    )

    df = _ccm().collect("sbom_artifacts")

    assert str(df["first_seen_at"].dt.tz) == "UTC"
    assert str(df["is_version_unpinned"].dtype) == "boolean"
    assert str(df["validated_in_runtime"].dtype) == "boolean"
    assert isinstance(df.loc[0, "licenses"], str)
    assert '"MIT"' in df.loc[0, "licenses"]
    assert '"CODE_LIBRARY"' in df.loc[0, "artifact_type"]


@responses.activate
def test_sbom_artifacts_empty_returns_declared_columns() -> None:
    _add_token()
    responses.add(
        responses.POST,
        ENDPOINT,
        json=_page([], has_next=False, cursor=None),
        status=200,
    )

    df = _ccm().collect("sbom_artifacts")

    assert len(df) == 0
    assert "asset_region" in df.columns
    assert "first_seen_at" in df.columns
