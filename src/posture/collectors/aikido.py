"""Aikido Security collector.

Raw ``requests`` against Aikido's public REST API (``/api/public/v1``), no
vendor SDK. Auth is OAuth2 client-credentials: the client id and secret go in
a Basic ``Authorization`` header to ``/api/oauth/token`` on the workspace's
regional host, and the returned bearer token (one hour) is refreshed ahead of
expiry by the base class. A workspace lives in exactly one region (``eu``,
``us``, ``au`` or ``me``), set with the optional ``region`` key and defaulting
to ``eu``.

Every list endpoint takes ``page`` (from 0) and ``per_page``. Only
``open-issue-groups`` sends an ``X-Has-Next-Page`` header (its pages can come
back short once filtered), so it follows that; the others end on the first
page with fewer rows than were asked for. ``users`` is not paginated. The
documented limit is 20 calls a minute per workspace, answered with a 429 and
``Retry-After``, which the base class honours; the issue export asks for 1000
rows a page to keep the call count down.

The manifest lives in ``_aikido_manifest.py``. Not collected: the compliance
overviews, pentests, SBOM and licence exports, Zen firewall apps, endpoint
protection, autofix and every write endpoint.

**Caveat:** only the ``eu`` region was verified live, against a workspace with
code repositories, domains, users, issue groups and issues. ``clouds``,
``containers``, ``teams`` and ``virtual_machines`` were empty there, so their
columns come from the API reference alone, as does the token host of the
other three regions.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, ClassVar

from posture.base import Collector, RateLimitedSignal, UnauthorizedSignal
from posture.collectors._aikido_manifest import MANIFEST
from posture.exceptions import AuthenticationError

logger = logging.getLogger("posture.collectors.aikido")

_REGION_HOSTS = {
    "eu": "app.aikido.dev",
    "us": "app.us.aikido.dev",
    "au": "app.au.aikido.dev",
    "me": "app.me.aikido.dev",
}
_REQUEST_TIMEOUT = 120


class AikidoCollector(Collector):
    env_prefix = "AIKIDO"
    display_name = "Aikido Security"
    manifest = MANIFEST
    config_keys: ClassVar[dict[str, bool]] = {
        "client_id": True,
        "secret_key": True,
        "region": False,
    }

    def __init__(
        self, config: dict[str, Any] | None = None, *, record_limit: int | None = None
    ) -> None:
        super().__init__(config, record_limit=record_limit)
        region = str(self._config.get("region", "eu")).strip().lower()
        if region not in _REGION_HOSTS:
            raise ValueError(
                f"Unknown Aikido region '{region}': use one of "
                f"{', '.join(_REGION_HOSTS)} (config 'region' or AIKIDO_REGION)"
            )
        self._host = f"https://{_REGION_HOSTS[region]}"

    def _authenticate(self) -> None:
        response = self._session.post(
            f"{self._host}/api/oauth/token",
            auth=(self._config["client_id"], self._config["secret_key"]),
            data={"grant_type": "client_credentials"},
            timeout=30,
        )
        if response.status_code in (400, 401):
            raise AuthenticationError(
                "Aikido rejected the client credentials",
                source="aikido",
                hint="check AIKIDO_CLIENT_ID / AIKIDO_SECRET_KEY and AIKIDO_REGION",
            )
        response.raise_for_status()

        token = response.json()
        self._session.headers["Authorization"] = f"Bearer {token['access_token']}"
        self._session.headers["Accept"] = "application/json"
        self._token_expires_at = datetime.now(timezone.utc) + timedelta(
            seconds=int(token.get("expires_in", 3600))
        )

    def _fetch_page(
        self, resource: str, kwargs: dict[str, Any], cursor: Any
    ) -> tuple[list[dict[str, Any]], Any]:
        spec = MANIFEST[resource]
        page_size = spec.get("page_size")
        page = cursor if cursor is not None else 0

        params: dict[str, Any] = {**spec["params"], **kwargs}
        if page_size is not None:
            params.update({"page": page, "per_page": page_size})

        response = self._session.get(
            f"{self._host}/api/public/v1{spec['endpoint']}",
            params=params,
            timeout=_REQUEST_TIMEOUT,
        )
        if response.status_code == 429:
            retry_after = response.headers.get("Retry-After")
            raise RateLimitedSignal(
                retry_after=float(retry_after) if retry_after else None
            )
        if response.status_code in (401, 403):
            raise UnauthorizedSignal()
        response.raise_for_status()
        records = response.json() or []

        for record in records:
            # -1 is Aikido's "never scanned", not a date.
            if record.get("last_scanned_at") == -1:
                record["last_scanned_at"] = None

        if page_size is None:
            return records, None
        header = spec.get("has_next_header")
        if header is not None:
            has_next = response.headers.get(header, "").lower() == "true"
        else:
            has_next = len(records) >= page_size
        return records, page + 1 if has_next else None
