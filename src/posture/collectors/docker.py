"""Docker Hub collector.

Raw ``requests`` against the Docker Hub API (``https://hub.docker.com/v2/``),
no vendor SDK. Auth is a username plus a personal access token (``dckr_pat_``
prefix): they are exchanged once at ``POST /v2/auth/token`` for a short-lived
session token that is sent as a bearer token. A **read-only** personal access
token is enough for everything this collector reads. An expired session token
shows up as a 401 and is renewed by the base class, so a long run keeps going.

``namespace`` is optional config: the Docker Hub user or organisation whose
repositories are collected. It defaults to ``username``. Set it to read an
organisation's repositories with a token that can see them.

Resources:

- ``repositories`` -- one row per repository in the namespace. The list
  endpoint (``GET /namespaces/<ns>/repositories``, paginated by ``next``)
  supplies the names, then each repository's own endpoint
  (``GET /namespaces/<ns>/repositories/<name>``) supplies the full record,
  fanned out via ``Collector._resumable_fanout``. The detail record adds the
  settings that matter for posture: ``immutable_tags_enabled`` and
  ``immutable_tags_rules``, the caller's ``permission_*`` flags,
  ``collaborator_count`` and ``is_automated``. ``is_private`` is the flag to
  watch: an anonymous caller sees only public repositories.
- ``tags`` -- one row per (repository, tag). Each repository's tags come from
  ``GET /namespaces/<ns>/repositories/<name>/tags``, paginated by ``next``.
  ``repository`` is injected client-side (the tag's own ``repository`` field
  is the numeric repository id, kept as ``repository_id``). Repositories are
  fetched ten at a time, so a run holds ten repositories' tags at once, not
  the whole account. ``tag_last_pulled`` and ``tag_last_pushed`` give staleness.
- ``tag_images`` -- one row per (tag, platform image), derived from ``tags``
  with no second API call. A multi-architecture tag has one row per
  platform. ``repository``, ``tag`` and ``tag_digest`` are the foreign keys.

Deliberately **not** collected: the account profile (``/users/<name>``), which
is personal data (full name, location, gravatar address) with no control
relevance; ``collaborators`` and ``orgs`` (both answered 200 but empty in the
account used to verify this collector, so their fields could not be confirmed);
and the access-token list (``/access-tokens``), which a read-only token cannot
read (HTTP 403). Vulnerability findings come from Docker Scout, a separate
service this collector does not call.

Rate limit: Docker Hub answers 429 when the window (600 requests in the
sample headers) is exhausted, with ``X-RateLimit-Reset`` as an epoch time.
The collector turns that into a wait, capped by the base class at 60 seconds.

**Live-verified** against a real account with a personal access token
(2026-12-05): login, ``repositories``, ``tags`` and ``tag_images`` (one private
repository with one tag).
"""

from __future__ import annotations

import logging
import time
from collections.abc import Iterator
from typing import Any, ClassVar
from urllib.parse import quote

from posture.base import (
    Collector,
    PermissionDeniedSignal,
    RateLimitedSignal,
    UnauthorizedSignal,
)
from posture.exceptions import AuthenticationError

logger = logging.getLogger("posture.collectors.docker")

_HUB = "https://hub.docker.com"
_PAGE_SIZE = 100
_FANOUT_MAX_WORKERS = 5
# Repositories whose tags are fetched per _fetch_page call: bounds the memory a
# tags run holds while still fanning out across a few threads.
_TAG_REPOS_PER_PAGE = 10

MANIFEST: dict[str, dict[str, Any]] = {
    "repositories": {
        "endpoint": "/v2/namespaces/<namespace>/repositories/<name>",
        "columns": {
            "namespace": ("namespace", "str"),
            "name": ("name", "str"),
            "repository_type": ("repository_type", "str"),
            "description": ("description", "str"),
            "affiliation": ("affiliation", "str"),
            "is_private": ("is_private", "bool"),
            "is_automated": ("is_automated", "bool"),
            "status": ("status", "int"),
            "status_description": ("status_description", "str"),
            "pull_count": ("pull_count", "int"),
            "star_count": ("star_count", "int"),
            "collaborator_count": ("collaborator_count", "int"),
            "storage_size": ("storage_size", "int"),
            "content_types": ("content_types", "json"),
            "media_types": ("media_types", "json"),
            "categories": ("categories", "json"),
            "immutable_tags_enabled": ("immutable_tags_settings.enabled", "bool"),
            "immutable_tags_rules": ("immutable_tags_settings.rules", "json"),
            "permission_read": ("permissions.read", "bool"),
            "permission_write": ("permissions.write", "bool"),
            "permission_admin": ("permissions.admin", "bool"),
            "date_registered": ("date_registered", "datetime"),
            "last_updated": ("last_updated", "datetime"),
            "last_modified": ("last_modified", "datetime"),
        },
    },
    "tags": {
        # requires "repositories" so the base class caches the repository
        # records, though tags only needs the names. _repository is injected.
        "requires": "repositories",
        "endpoint": "/v2/namespaces/<namespace>/repositories/<name>/tags",
        "columns": {
            "repository": ("_repository", "str"),
            "repository_id": ("repository", "int"),
            "id": ("id", "int"),
            "name": ("name", "str"),
            "digest": ("digest", "str"),
            "tag_status": ("tag_status", "str"),
            "full_size": ("full_size", "int"),
            "media_type": ("media_type", "str"),
            "content_type": ("content_type", "str"),
            "v2": ("v2", "bool"),
            "creator": ("creator", "int"),
            "last_updater": ("last_updater", "int"),
            "last_updater_username": ("last_updater_username", "str"),
            "last_updated": ("last_updated", "datetime"),
            "tag_last_pushed": ("tag_last_pushed", "datetime"),
            "tag_last_pulled": ("tag_last_pulled", "datetime"),
        },
    },
    "tag_images": {
        "derived_from": "tags",
        "record_path": "images",
        "columns": {
            "repository": ("$parent._repository", "str"),
            "tag": ("$parent.name", "str"),
            "tag_digest": ("$parent.digest", "str"),
            "digest": ("digest", "str"),
            "architecture": ("architecture", "str"),
            "os": ("os", "str"),
            "os_version": ("os_version", "str"),
            "os_features": ("os_features", "str"),
            "variant": ("variant", "str"),
            "features": ("features", "str"),
            "size": ("size", "int"),
            "status": ("status", "str"),
            "last_pulled": ("last_pulled", "datetime"),
            "last_pushed": ("last_pushed", "datetime"),
        },
    },
}


def _retry_after(response: Any) -> float | None:
    """Seconds to wait after a 429: ``Retry-After`` if sent, otherwise the
    time until ``X-RateLimit-Reset`` (an epoch), at least one second."""
    header = response.headers.get("Retry-After")
    if header:
        try:
            return float(header)
        except ValueError:
            return None
    reset = response.headers.get("X-RateLimit-Reset")
    if reset:
        try:
            return max(float(reset) - time.time(), 1.0)
        except ValueError:
            return None
    return None


class DockerCollector(Collector):
    env_prefix = "DOCKER"
    display_name = "Docker Hub"
    manifest = MANIFEST
    config_keys: ClassVar[dict[str, bool]] = {
        "username": True,
        "token": True,
        "namespace": False,
    }

    def __init__(
        self, config: dict[str, Any] | None = None, *, record_limit: int | None = None
    ) -> None:
        super().__init__(config, record_limit=record_limit)
        self._namespace = (
            str(self._config.get("namespace") or "").strip() or self._config["username"]
        )
        self._tag_repositories: list[str] = []

    def _authenticate(self) -> None:
        # Drop any earlier session token so a renewal never sends the expired one.
        self._session.headers.pop("Authorization", None)
        response = self._session.post(
            f"{_HUB}/v2/auth/token",
            json={
                "identifier": self._config["username"],
                "secret": self._config["token"],
            },
            timeout=30,
        )
        if response.status_code in (400, 401, 403):
            raise AuthenticationError(
                "Docker Hub rejected the username and access token",
                source="docker",
                hint="check DOCKER_USERNAME and DOCKER_TOKEN",
            )
        response.raise_for_status()
        self._session.headers["Authorization"] = (
            f"Bearer {response.json()['access_token']}"
        )
        self._session.headers["Accept"] = "application/json"

    def _fetch_page(
        self, resource: str, kwargs: dict[str, Any], cursor: Any
    ) -> tuple[list[dict[str, Any]], Any]:
        if resource == "repositories":
            return self._fetch_repositories(cursor)
        return self._fetch_tags_page(cursor)

    def _fetch_repositories(self, cursor: Any) -> tuple[list[dict[str, Any]], Any]:
        if cursor is not None:
            return [], None  # the whole fan-out completes on the first call
        names = [
            repo["name"]
            for page in self._paged(self._repositories_url(), _PAGE_SIZE)
            for repo in page
        ]
        if not names:
            return [], None
        workers = max(1, min(_FANOUT_MAX_WORKERS, len(names)))
        records = self._resumable_fanout(
            "repositories", names, self._fetch_repository, workers
        )
        return records, None

    def _fetch_repository(self, name: str) -> dict[str, Any] | None:
        response = self._get(f"{self._repositories_url()}/{quote(name, safe='')}")
        return None if response is None else response.json()

    def _fetch_tags_page(self, cursor: Any) -> tuple[list[dict[str, Any]], Any]:
        if cursor is None:
            self._tag_repositories = [
                repo["name"] for repo in self._get_raw("repositories", {})
            ]
        start = cursor or 0
        chunk = self._tag_repositories[start : start + _TAG_REPOS_PER_PAGE]
        if not chunk:
            return [], None
        workers = max(1, min(_FANOUT_MAX_WORKERS, len(chunk)))
        records = self._resumable_fanout(
            "tags", chunk, self._fetch_tags_for_repository, workers
        )
        following = start + len(chunk)
        more = following < len(self._tag_repositories)
        return records, (following if more else None)

    def _fetch_tags_for_repository(self, name: str) -> list[dict[str, Any]]:
        url = f"{self._repositories_url()}/{quote(name, safe='')}/tags"
        records: list[dict[str, Any]] = []
        for page in self._paged(url, _PAGE_SIZE):
            for tag in page:
                tag["_repository"] = name
                records.append(tag)
        return records

    def _repositories_url(self) -> str:
        return f"{_HUB}/v2/namespaces/{quote(self._namespace, safe='')}/repositories"

    def _paged(self, url: str, page_size: int) -> Iterator[list[dict[str, Any]]]:
        """Yield each page's ``results``, following ``next`` until it is null.

        ``next`` is a full URL carrying its own query string. It is only
        followed when it stays on Docker Hub, so the session token can never be
        sent to a host the response chose.
        """
        next_url: str | None = url
        params: dict[str, Any] | None = {"page_size": page_size}
        while next_url:
            response = self._get(next_url, params=params)
            if response is None:
                return
            payload = response.json()
            yield payload.get("results") or []
            next_url = payload.get("next")
            params = None
            if next_url and not next_url.startswith(f"{_HUB}/"):
                raise ValueError(
                    f"Docker Hub returned a 'next' link off {_HUB}: {next_url[:80]}"
                )

    def _get(self, url: str, params: dict[str, Any] | None = None) -> Any:
        """GET ``url``. Returns ``None`` for a 404 (the item is gone), so a
        repository deleted between the list and its detail call is skipped."""
        response = self._session.get(url, params=params, timeout=30)
        if response.status_code == 429:
            raise RateLimitedSignal(retry_after=_retry_after(response))
        if response.status_code == 401:
            raise UnauthorizedSignal()
        if response.status_code == 403:
            raise PermissionDeniedSignal(f"403 Forbidden for {url.split('?')[0]}")
        if response.status_code == 404:
            return None
        response.raise_for_status()
        return response
