import json
from pathlib import Path

from posture.collectors.docker import MANIFEST
from posture.parse import parse

FIXTURES = Path(__file__).parent / "fixtures" / "docker"


def _load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text())


def _tags() -> list[dict]:
    raw = _load("tags_app_api.json")["results"]
    for tag in raw:
        tag["_repository"] = "app-api"
    return raw


def test_repositories_page() -> None:
    raw = [_load("repo_app_api.json"), _load("repo_app_web.json")]

    df = parse(raw, MANIFEST["repositories"], resource="repositories")

    assert list(df["name"]) == ["app-api", "app-web"]
    assert df.loc[0, "pull_count"] == 42
    assert df.loc[0, "storage_size"] == 123456789
    assert df.loc[0, "status"] == 1
    assert df.loc[0, "content_types"] == '["image"]'
    assert df.loc[0, "categories"] == "[]"
    assert df.loc[1, "collaborator_count"] == 2
    assert df["last_updated"].dtype == "datetime64[us, UTC]"
    assert df["date_registered"].dtype == "datetime64[us, UTC]"


def test_tags_page_keeps_the_numeric_repository_id_apart_from_the_name() -> None:
    df = parse(_tags(), MANIFEST["tags"], resource="tags")

    assert list(df["repository"]) == ["app-api", "app-api"]
    assert list(df["repository_id"]) == [555, 555]
    assert list(df["tag_status"]) == ["active", "active"]
    assert df.loc[0, "full_size"] == 100000000
    assert bool(df.loc[0, "v2"]) is True
    assert df["tag_last_pushed"].dtype == "datetime64[us, UTC]"
    assert df["tag_last_pulled"].isna().tolist() == [False, True]


def test_tag_images_explode_one_row_per_platform_with_parent_keys() -> None:
    df = parse(_tags(), MANIFEST["tag_images"], resource="tag_images")

    assert len(df) == 3
    assert list(df["tag"]) == ["latest", "latest", "v1"]
    assert list(df["architecture"]) == ["amd64", "arm64", "amd64"]
    assert list(df["repository"]) == ["app-api"] * 3
    assert df.loc[1, "variant"] == "v8"
    assert df["variant"].isna().tolist() == [True, False, True]
    assert df.loc[0, "size"] == 50000000
    assert df["last_pulled"].dtype == "datetime64[us, UTC]"


def test_empty_results_keep_the_full_declared_columns() -> None:
    for resource, spec in MANIFEST.items():
        df = parse([], spec, resource=resource)

        assert df.empty
        assert list(df.columns) == list(spec["columns"])
