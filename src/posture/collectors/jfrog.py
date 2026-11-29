"""JFrog Platform collector.

Raw ``requests`` against one JFrog Platform URL (``https://<tenant>.jfrog.io``),
no vendor SDK. One access token, sent as ``Authorization: Bearer``, covers
every service: Artifactory (repositories, storage, security, artifacts),
Xray (violations, watches, policies, ignore rules, indexed repositories),
Access (projects, project roles, tokens) and Catalog (GraphQL). Tables live in
``_jfrog_manifest.py``.

What the token can read decides what comes back: Xray and Catalog also depend
on the tenant's licence tier. Each resource is collected on its own, so a
service the tenant does not have fails only its own resources.

Pagination differs per endpoint, all verified against a live tenant:

* Xray violations: ``offset`` is a **page number** (1-based), ``limit`` up to
  1000, ordered by ``created`` so new violations land on the last page.
* Artifacts: AQL ``sort`` + ``offset`` + ``limit`` over ``items``.
* Catalog: GraphQL relay connections (``first`` / ``after`` / ``pageInfo``).
* Everything else is a single response, or a list plus one detail call per
  item (repositories, users, groups, permissions, project roles).

**Caveat:** the Catalog schema is not introspectable on JFrog's side, so
``catalog_packages`` and ``catalog_labels`` expose only the fields that were
confirmed to exist. The tenant used to validate this had an empty Catalog, so
those two tables are verified for query shape but not against real rows;
likewise ``xray_ignore_rules`` (no rules on that tenant) is paged by
``page_num`` / ``num_of_rows`` per the Xray docs, unverified.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, ClassVar
from urllib.parse import quote

import requests

from posture.base import (
    Collector,
    PermissionDeniedSignal,
    RateLimitedSignal,
    TransientServerErrorSignal,
    UnauthorizedSignal,
)
from posture.collectors._jfrog_manifest import MANIFEST

logger = logging.getLogger("posture.collectors.jfrog")

_REQUEST_TIMEOUT = 120
_VIOLATIONS_PAGE_SIZE = 1000
_AQL_PAGE_SIZE = 1000
_CATALOG_PAGE_SIZE = 100
_IGNORE_RULES_PAGE_SIZE = 100
_MAX_FANOUT_WORKERS = 5
_DEFAULT_BIN_MGR_ID = "default"
_SECRET_KEY = re.compile(r"password|secret|token|apikey|api_key", re.IGNORECASE)

# resource -> (list path, key of the item name in a list entry, detail path,
# extra detail query params). The list call yields names; the detail call
# yields the record.
_DETAIL_FANOUT: dict[str, tuple[str, str, str, dict[str, str]]] = {
    "artifactory_repositories": (
        "/artifactory/api/repositories",
        "key",
        "/artifactory/api/repositories/{name}",
        {},
    ),
    "artifactory_users": (
        "/artifactory/api/security/users",
        "name",
        "/artifactory/api/security/users/{name}",
        {},
    ),
    "artifactory_groups": (
        "/artifactory/api/security/groups",
        "name",
        "/artifactory/api/security/groups/{name}",
        {"includeUsers": "true"},
    ),
    "artifactory_permissions": (
        "/artifactory/api/v2/security/permissions",
        "name",
        "/artifactory/api/v2/security/permissions/{name}",
        {},
    ),
}

# The relay ``after`` argument is typed ``Cursor``, not ``String``.
_CATALOG_QUERY = (
    "query($first: Int!, $after: Cursor) {{ {root} {{ "
    "{search}(first: $first, after: $after) {{ "
    "edges {{ node {{ {fields} }} }} "
    "pageInfo {{ hasNextPage endCursor }} }} }} }}"
)

_CATALOG_QUERIES = {
    "catalog_packages": (
        _CATALOG_QUERY.format(
            root="customPackages",
            search="searchPackages",
            fields="name type namespace ecosystem",
        ),
        ("customPackages", "searchPackages"),
    ),
    "catalog_labels": (
        _CATALOG_QUERY.format(
            root="customCatalogLabels",
            search="searchLabels",
            fields="name description createdAt",
        ),
        ("customCatalogLabels", "searchLabels"),
    ),
}


def _redact(value: Any) -> Any:
    """Copy of a config document with secret-looking values blanked."""
    if isinstance(value, dict):
        return {
            k: ("***" if _SECRET_KEY.search(k) and v else _redact(v))
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [_redact(v) for v in value]
    return value


class JfrogCollector(Collector):
    env_prefix = "JFROG"
    display_name = "JFrog"
    manifest = MANIFEST
    config_keys: ClassVar[dict[str, bool]] = {"endpoint": True, "token": True}
    url_config_keys: tuple[str, ...] = ("endpoint",)

    def __init__(
        self, config: dict[str, Any] | None = None, *, record_limit: int | None = None
    ) -> None:
        super().__init__(config, record_limit=record_limit)
        self._base_url = self._config["endpoint"]

    def _authenticate(self) -> None:
        self._session.headers["Authorization"] = f"Bearer {self._config['token']}"
        self._session.headers["Accept"] = "application/json"

    # ----- transport -----------------------------------------------------

    def _request(self, method: str, path: str, **kwargs: Any) -> requests.Response:
        response = self._session.request(
            method, self._base_url + path, timeout=_REQUEST_TIMEOUT, **kwargs
        )
        status = response.status_code
        if status == 429:
            retry_after = response.headers.get("Retry-After")
            raise RateLimitedSignal(
                retry_after=float(retry_after) if retry_after else None
            )
        if status == 401:
            raise UnauthorizedSignal()
        if status == 403:
            raise PermissionDeniedSignal(
                f"403 Forbidden for {path}: the token cannot read this resource, or "
                f"the service is not licensed on this tenant: {response.text[:200]}"
            )
        if status in (502, 503, 504):
            retry_after = response.headers.get("Retry-After")
            raise TransientServerErrorSignal(
                status, float(retry_after) if retry_after else None
            )
        if not response.ok:
            # raise_for_status() drops the body, which is where JFrog (and
            # GraphQL) explain what was wrong with the request.
            raise requests.exceptions.HTTPError(
                f"{status} for {path}: {response.text[:300]}", response=response
            )
        return response

    def _get_json(self, path: str, params: dict[str, Any] | None = None) -> Any:
        return self._request("GET", path, params=params).json()

    # ----- paging --------------------------------------------------------

    def _fetch_page(
        self, resource: str, kwargs: dict[str, Any], cursor: Any
    ) -> tuple[list[dict[str, Any]], Any]:
        if resource == "xray_violations":
            return self._violations_page(kwargs, cursor)
        if resource == "artifactory_artifacts":
            return self._artifacts_page(kwargs, cursor)
        if resource in _CATALOG_QUERIES:
            return self._catalog_page(resource, cursor)
        if resource == "xray_ignore_rules":
            return self._ignore_rules_page(cursor)
        if cursor is not None:
            return [], None  # single-response resources finish on the first call
        if resource in _DETAIL_FANOUT:
            return self._detail_fanout(resource), None
        if resource == "access_project_roles":
            return self._project_roles(), None
        return self._single(resource, kwargs), None

    def _single(self, resource: str, kwargs: dict[str, Any]) -> list[dict[str, Any]]:
        if resource == "artifactory_storage_info":
            return [self._get_json("/artifactory/api/storageinfo")]
        if resource == "xray_watches":
            return self._get_json("/xray/api/v2/watches")
        if resource == "xray_policies":
            return self._get_json("/xray/api/v2/policies")["result"]
        if resource == "xray_repositories":
            bin_mgr_id = kwargs.get("bin_mgr_id", _DEFAULT_BIN_MGR_ID)
            body = self._get_json(
                f"/xray/api/v1/binMgr/{quote(bin_mgr_id, safe='')}/repos"
            )
            return [
                {**repo, "_bin_mgr_id": bin_mgr_id, "_indexed": indexed}
                for key, indexed in (
                    ("indexed_repos", True),
                    ("non_indexed_repos", False),
                )
                for repo in body.get(key, [])
            ]
        if resource == "access_projects":
            return self._get_json("/access/api/v1/projects")
        if resource == "access_tokens":
            return self._get_json("/access/api/v1/tokens")["tokens"]
        raise KeyError(resource)  # manifest and handlers out of step

    def _detail_fanout(self, resource: str) -> list[dict[str, Any]]:
        list_path, name_key, detail_path, params = _DETAIL_FANOUT[resource]
        entries = self._get_json(list_path)
        names = [entry[name_key] for entry in entries]
        list_urls = {entry[name_key]: entry.get("url") for entry in entries}

        def fetch_one(name: str) -> dict[str, Any] | None:
            try:
                detail = self._get_json(
                    detail_path.format(name=quote(name, safe="")), params
                )
            except requests.exceptions.HTTPError as exc:
                if exc.response is None or exc.response.status_code != 404:
                    raise
                logger.info(
                    "%s: %s vanished since the list call (404), skipping",
                    resource,
                    name,
                    extra={"source": "jfrog", "resource": resource},
                )
                return None
            if resource == "artifactory_repositories":
                detail["_list_url"] = list_urls[name]
                detail["_config"] = _redact(dict(detail))
            return detail

        return self._resumable_fanout(resource, names, fetch_one, _MAX_FANOUT_WORKERS)

    def _project_roles(self) -> list[dict[str, Any]]:
        keys = [p["project_key"] for p in self._get_raw("access_projects", {})]

        def fetch_one(project_key: str) -> list[dict[str, Any]]:
            roles = self._get_json(
                f"/access/api/v1/projects/{quote(project_key, safe='')}/roles"
            )
            for role in roles:
                role["_project_key"] = project_key
            return roles

        return self._resumable_fanout(
            "access_project_roles", keys, fetch_one, _MAX_FANOUT_WORKERS
        )

    def _violations_page(
        self, kwargs: dict[str, Any], cursor: Any
    ) -> tuple[list[dict[str, Any]], Any]:
        page = cursor if cursor is not None else 1
        body = self._request(
            "POST",
            "/xray/api/v1/violations",
            json={
                "filters": kwargs.get("filters", {}),
                "pagination": {
                    "order_by": "created",
                    "direction": "asc",
                    "limit": _VIOLATIONS_PAGE_SIZE,
                    "offset": page,
                },
            },
        ).json()
        records = body.get("violations", [])
        done = len(
            records
        ) < _VIOLATIONS_PAGE_SIZE or page * _VIOLATIONS_PAGE_SIZE >= body.get(
            "total_violations", 0
        )
        return records, None if done else page + 1

    def _artifacts_page(
        self, kwargs: dict[str, Any], cursor: Any
    ) -> tuple[list[dict[str, Any]], Any]:
        offset = cursor if cursor is not None else 0
        criteria: dict[str, Any] = {"type": "file"}
        if kwargs.get("repos"):
            criteria["repo"] = {"$in": list(kwargs["repos"])}
        fields = (
            '"repo","path","name","type","size","created","created_by","modified",'
            '"modified_by","updated","actual_sha1","sha256"'
        )
        aql = (
            f"items.find({json.dumps(criteria)}).include({fields})"
            '.sort({"$asc":["repo","path","name"]})'
            f".offset({offset}).limit({_AQL_PAGE_SIZE})"
        )
        records = self._request(
            "POST",
            "/artifactory/api/search/aql",
            data=aql,
            headers={"Content-Type": "text/plain"},
        ).json()["results"]
        return records, (
            offset + len(records) if len(records) == _AQL_PAGE_SIZE else None
        )

    def _catalog_page(
        self, resource: str, cursor: Any
    ) -> tuple[list[dict[str, Any]], Any]:
        query, path = _CATALOG_QUERIES[resource]
        body = self._request(
            "POST",
            "/catalog/api/v1/custom/graphql",
            json={
                "query": query,
                "variables": {"first": _CATALOG_PAGE_SIZE, "after": cursor},
            },
        ).json()
        if body.get("errors"):
            messages = "; ".join(e.get("message", "?") for e in body["errors"])
            raise RuntimeError(f"Catalog GraphQL error for {resource}: {messages}")
        connection = body["data"][path[0]][path[1]]
        records = [edge["node"] for edge in connection["edges"]]
        page_info = connection["pageInfo"]
        return records, page_info["endCursor"] if page_info["hasNextPage"] else None

    def _ignore_rules_page(self, cursor: Any) -> tuple[list[dict[str, Any]], Any]:
        page = cursor if cursor is not None else 1
        body = self._get_json(
            "/xray/api/v1/ignore_rules",
            {"page_num": page, "num_of_rows": _IGNORE_RULES_PAGE_SIZE},
        )
        records = body.get("data", [])
        done = page * _IGNORE_RULES_PAGE_SIZE >= body.get("total_count", 0)
        return records, None if done or not records else page + 1
