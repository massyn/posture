"""Mailgun collector.

Raw ``requests`` against the Mailgun API, no vendor SDK. Auth is HTTP Basic
with the fixed username ``api`` and an API key as the password. There is no
OAuth flow and no token exchange.

Mailgun has no read-only key. Reading ``api_keys``, ``users`` and
``dkim_keys`` needs an account-level key, and an account-level key can also
send mail and change domains. A key with less access still works for the
tables it can read: the others stop the run with a permission error (HTTP
403 or 401). Keep the key in a secret store and rotate it on a schedule.

``region`` is optional config, ``us`` (default) or ``eu``. Mailgun serves a
domain from one region only, and a key may be accepted by both, so set it to
where the account lives.

Resources:

- ``domains`` -- one row per sending domain, from ``GET /v4/domains`` (paged by
  ``limit`` and ``skip``). ``require_tls``, ``spam_action``, ``message_ttl``,
  ``wildcard``, ``is_disabled`` and ``use_automatic_sender_security`` are the
  settings that matter for posture.
- ``domain_tracking`` -- one row per domain, from
  ``GET /v3/domains/<domain>/tracking``: whether open, click and unsubscribe
  tracking are on. The footer text is not collected.
- ``dkim_keys`` -- one row per DKIM key, from ``GET /v1/dkim/keys`` (paged by
  the ``paging.next`` link). ``dns_record`` is the DNS record to publish, kept
  as JSON.
- ``api_keys`` -- one row per API key, from ``GET /v1/keys``: ``kind``,
  ``role``, ``is_disabled``, the creator and the created and updated dates.
  This is the key inventory, which is the main reason to collect Mailgun.
- ``users`` -- one row per account user, from ``GET /v5/users``: ``role``,
  ``is_master`` and the two-factor and password-age fields.
- ``ips`` -- one row per sending IP, from ``GET /v3/ips`` (the ``details``
  list).

Deliberately **not** collected: bounces, complaints, unsubscribes, events and
stats (message-level activity, not configuration); mailing lists (none on the
account used to verify this collector); and webhooks and SMTP credentials,
because the account used to verify this collector had none, so their response
shape could not be confirmed. A webhook URL can also carry a secret. A user's
last login address, preferences and region data are personal and have no
control relevance.

**Live-verified** against a real account with an account-level key
(2026-12-05): ``domains``, ``domain_tracking``, ``dkim_keys``, ``api_keys``,
``users`` and ``ips``.
"""

from __future__ import annotations

import logging
from typing import Any, ClassVar
from urllib.parse import quote

from posture.base import (
    Collector,
    PermissionDeniedSignal,
    RateLimitedSignal,
    TransientServerErrorSignal,
    UnauthorizedSignal,
)

logger = logging.getLogger("posture.collectors.mailgun")

_BASES = {"us": "https://api.mailgun.net", "eu": "https://api.eu.mailgun.net"}
_PAGE_SIZE = 100
_FANOUT_MAX_WORKERS = 5
# Mailgun returns the odd one-off 500, so these are retried by the base class.
_TRANSIENT_SERVER_ERROR_CODES = frozenset({500, 502, 503, 504})
_SERVER_ERROR_RETRY_AFTER_SECONDS = 5.0

MANIFEST: dict[str, dict[str, Any]] = {
    "domains": {
        "endpoint": "/v4/domains",
        "columns": {
            "id": ("id", "str"),
            "name": ("name", "str"),
            "state": ("state", "str"),
            "type": ("type", "str"),
            "created_at": ("created_at", "datetime"),
            "is_disabled": ("is_disabled", "bool"),
            "require_tls": ("require_tls", "bool"),
            "skip_verification": ("skip_verification", "bool"),
            "spam_action": ("spam_action", "str"),
            "message_ttl": ("message_ttl", "int"),
            "encrypt_incoming_message": ("encrypt_incoming_message", "bool"),
            "use_automatic_sender_security": (
                "use_automatic_sender_security",
                "bool",
            ),
            "wildcard": ("wildcard", "bool"),
            "smtp_login": ("smtp_login", "str"),
            "web_prefix": ("web_prefix", "str"),
            "web_scheme": ("web_scheme", "str"),
        },
    },
    "domain_tracking": {
        "requires": "domains",
        "endpoint": "/v3/domains/<domain>/tracking",
        "columns": {
            "domain": ("_domain", "str"),
            "open_active": ("open.active", "bool"),
            "open_place_at_the_top": ("open.place_at_the_top", "bool"),
            "click_active": ("click.active", "bool"),
            "unsubscribe_active": ("unsubscribe.active", "bool"),
            "web_scheme": ("web_scheme", "str"),
        },
    },
    "dkim_keys": {
        "endpoint": "/v1/dkim/keys",
        "columns": {
            "signing_domain": ("signing_domain", "str"),
            "selector": ("selector", "str"),
            "dns_record": ("dns_record", "json"),
        },
    },
    "api_keys": {
        "endpoint": "/v1/keys",
        "columns": {
            "id": ("id", "str"),
            "description": ("description", "str"),
            "kind": ("kind", "str"),
            "role": ("role", "str"),
            "is_disabled": ("is_disabled", "bool"),
            "domain_name": ("domain_name", "str"),
            "user_name": ("user_name", "str"),
            "requestor": ("requestor", "str"),
            "created_at": ("created_at", "datetime"),
            "updated_at": ("updated_at", "datetime"),
        },
    },
    "users": {
        "endpoint": "/v5/users",
        "columns": {
            "id": ("id", "str"),
            "account_id": ("account_id", "str"),
            "email": ("email", "str"),
            "name": ("name", "str"),
            "role": ("role", "str"),
            "is_master": ("is_master", "bool"),
            "is_disabled": ("is_disabled", "bool"),
            "activated": ("activated", "bool"),
            "tfa_enabled": ("tfa_enabled", "bool"),
            "tfa_active": ("tfa_active", "bool"),
            "tfa_created_at": ("tfa_created_at", "datetime"),
            "password_updated_at": ("password_updated_at", "datetime"),
        },
    },
    "ips": {
        "endpoint": "/v3/ips",
        "columns": {
            "ip": ("ip", "str"),
            "dedicated": ("dedicated", "bool"),
            "enabled": ("enabled", "bool"),
            "is_on_warmup": ("is_on_warmup", "bool"),
        },
    },
}


class MailgunCollector(Collector):
    env_prefix = "MAILGUN"
    display_name = "Mailgun"
    manifest = MANIFEST
    config_keys: ClassVar[dict[str, bool]] = {"api_key": True, "region": False}

    def __init__(
        self, config: dict[str, Any] | None = None, *, record_limit: int | None = None
    ) -> None:
        super().__init__(config, record_limit=record_limit)
        region = str(self._config.get("region") or "us").strip().lower()
        if region not in _BASES:
            raise ValueError(f"Mailgun region must be 'us' or 'eu', not {region!r}")
        self._base = _BASES[region]

    def _authenticate(self) -> None:
        self._session.auth = ("api", self._config["api_key"])
        self._session.headers["Accept"] = "application/json"

    def _fetch_page(
        self, resource: str, kwargs: dict[str, Any], cursor: Any
    ) -> tuple[list[dict[str, Any]], Any]:
        if resource == "domains":
            return self._fetch_domains_page(cursor)
        if resource == "domain_tracking":
            return self._fetch_tracking(cursor)
        if resource == "dkim_keys":
            return self._fetch_dkim_page(cursor)
        if cursor is not None:
            return [], None  # the remaining resources are single calls
        payload = self._get(self._base + MANIFEST[resource]["endpoint"]).json()
        if resource == "users":
            return payload.get("users") or [], None
        if resource == "ips":
            return payload.get("details") or [], None
        return payload.get("items") or [], None

    def _fetch_domains_page(self, cursor: Any) -> tuple[list[dict[str, Any]], Any]:
        skip = cursor or 0
        payload = self._get(
            f"{self._base}/v4/domains", params={"limit": _PAGE_SIZE, "skip": skip}
        ).json()
        items = payload.get("items") or []
        following = skip + len(items)
        more = bool(items) and following < payload.get("total_count", following)
        return items, (following if more else None)

    def _fetch_tracking(self, cursor: Any) -> tuple[list[dict[str, Any]], Any]:
        if cursor is not None:
            return [], None  # the whole fan-out completes on the first call
        names = [domain["name"] for domain in self._get_raw("domains", {})]
        if not names:
            return [], None
        workers = max(1, min(_FANOUT_MAX_WORKERS, len(names)))
        records = self._resumable_fanout(
            "domain_tracking", names, self._fetch_tracking_for_domain, workers
        )
        return records, None

    def _fetch_tracking_for_domain(self, name: str) -> dict[str, Any] | None:
        response = self._get(
            f"{self._base}/v3/domains/{quote(name, safe='')}/tracking",
            missing_ok=True,
        )
        if response is None:
            return None
        record = dict(response.json().get("tracking") or {})
        record["_domain"] = name
        return record

    def _fetch_dkim_page(self, cursor: Any) -> tuple[list[dict[str, Any]], Any]:
        url = cursor or f"{self._base}/v1/dkim/keys"
        params = {"limit": _PAGE_SIZE} if cursor is None else None
        payload = self._get(url, params=params).json()
        items = payload.get("items") or []
        next_url = (payload.get("paging") or {}).get("next")
        if not items or not next_url:
            return items, None
        if not next_url.startswith(f"{self._base}/"):
            raise ValueError(
                f"Mailgun returned a 'next' link off {self._base}: {next_url[:80]}"
            )
        return items, next_url

    def _get(
        self,
        url: str,
        params: dict[str, Any] | None = None,
        missing_ok: bool = False,
    ) -> Any:
        """GET ``url``. A 404 returns ``None`` when ``missing_ok`` is set (the
        item was deleted after it was listed) and is an error otherwise."""
        response = self._session.get(url, params=params, timeout=30)
        if response.status_code == 429:
            retry_after = response.headers.get("Retry-After")
            raise RateLimitedSignal(
                retry_after=float(retry_after) if retry_after else None
            )
        if response.status_code in _TRANSIENT_SERVER_ERROR_CODES:
            retry_after = response.headers.get("Retry-After")
            raise TransientServerErrorSignal(
                response.status_code,
                (
                    float(retry_after)
                    if retry_after
                    else _SERVER_ERROR_RETRY_AFTER_SECONDS
                ),
            )
        if response.status_code == 401:
            raise UnauthorizedSignal()
        if response.status_code == 403:
            raise PermissionDeniedSignal(f"403 Forbidden for {url.split('?')[0]}")
        if response.status_code == 404 and missing_ok:
            return None
        response.raise_for_status()
        return response
