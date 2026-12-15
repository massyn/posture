"""Cisco Meraki collector.

Raw ``requests`` against the Meraki Dashboard API v1, no vendor SDK. Auth is a
static API key sent as ``Authorization: Bearer <key>``. Meraki redirects some
calls to another of its own hosts, and ``requests`` drops the ``Authorization``
header on a cross-host redirect, so ``_rebuild_auth`` keeps it for Meraki's
domains only. The same host check guards ``Link`` header pagination.

Organisation-wide resources walk the organisations one at a time, one API page
per ``collect_page()`` page. Organisations with API access disabled are skipped
with a warning (``organizations`` still lists them, with ``api_enabled`` false).

Per-network settings fan out over the networks that have the matching product
type. The worker count is deliberately low: Meraki allows about 10 requests per
second per organisation, shared with every other API client of that
organisation.

``appliance_intrusion`` and ``appliance_malware`` depend on licensing. A network
that rejects the request (HTTP 400) yields a row with the reason in ``error``
rather than failing the whole resource.

**Caveat:** built from the API reference, not verified against a live tenant.
"""

from __future__ import annotations

import logging
from typing import Any, ClassVar
from urllib.parse import urlsplit

import requests

from posture.base import (
    Collector,
    PermissionDeniedSignal,
    RateLimitedSignal,
    UnauthorizedSignal,
)
from posture.collectors._meraki_manifest import MANIFEST

logger = logging.getLogger("posture.collectors.meraki")

_DEFAULT_ENDPOINT = "https://api.meraki.com"
_API_PATH = "/api/v1"
# Domains the API key may be sent to: the global and regional Meraki clouds.
_MERAKI_DOMAINS = (
    ".meraki.com",
    ".meraki.ca",
    ".meraki.cn",
    ".meraki.in",
    ".gov-meraki.com",
)
_DEFAULT_MAX_WORKERS = 3
_TIMEOUT_SECONDS = 60

_ORGANIZATION_PATHS: dict[str, str] = {
    "networks": "/organizations/{id}/networks",
    "devices": "/organizations/{id}/devices",
    "device_availabilities": "/organizations/{id}/devices/availabilities",
    "admins": "/organizations/{id}/admins",
    "login_security": "/organizations/{id}/loginSecurity",
    "firmware_upgrades": "/organizations/{id}/firmware/upgrades",
}

# resource -> (path, product type a network must have)
_NETWORK_PATHS: dict[str, tuple[str, str]] = {
    "appliance_firewall_rules": (
        "/networks/{id}/appliance/firewall/l3FirewallRules",
        "appliance",
    ),
    "wireless_ssids": ("/networks/{id}/wireless/ssids", "wireless"),
    "appliance_intrusion": (
        "/networks/{id}/appliance/security/intrusion",
        "appliance",
    ),
    "appliance_malware": ("/networks/{id}/appliance/security/malware", "appliance"),
}
_LICENSED_RESOURCES = {"appliance_intrusion", "appliance_malware"}

# Query parameters each organisation-wide endpoint accepts as kwargs.
_DEVICE_FILTERS = {"networkIds", "productTypes", "serials", "tags", "tagsFilterType"}
_QUERY_KWARGS: dict[str, set[str]] = {
    "organizations": set(),
    "networks": {
        "configTemplateId",
        "isBoundToConfigTemplate",
        "productTypes",
        "tags",
        "tagsFilterType",
    },
    "devices": _DEVICE_FILTERS
    | {"configurationUpdatedAfter", "mac", "model", "models", "name", "serial"},
    "device_availabilities": _DEVICE_FILTERS | {"statuses"},
    "admins": {"networkIds"},
    "login_security": set(),
    "firmware_upgrades": {"status", "productTypes"},
}
# Parameters Meraki expects in array form (``name[]=a&name[]=b``).
_ARRAY_PARAMS = {
    "models",
    "networkIds",
    "productTypes",
    "serials",
    "status",
    "statuses",
    "tags",
}


class _BadRequest(requests.HTTPError):
    """HTTP 400, carrying Meraki's ``errors`` detail."""


class MerakiCollector(Collector):
    env_prefix = "MERAKI"
    display_name = "Cisco Meraki"
    manifest = MANIFEST
    config_keys: ClassVar[dict[str, bool]] = {"api_key": True, "endpoint": False}
    url_config_keys = ("endpoint",)

    def __init__(
        self, config: dict[str, Any] | None = None, *, record_limit: int | None = None
    ) -> None:
        super().__init__(config, record_limit=record_limit)
        endpoint = self._config.get("endpoint", _DEFAULT_ENDPOINT)
        self._base_url = endpoint.removesuffix(_API_PATH) + _API_PATH
        self._default_rebuild_auth = self._session.rebuild_auth
        self._session.rebuild_auth = self._rebuild_auth

    def _authenticate(self) -> None:
        self._session.headers["Accept"] = "application/json"
        self._session.headers["Authorization"] = f"Bearer {self._config['api_key']}"

    def _is_trusted(self, url: str) -> bool:
        parts = urlsplit(url)
        host = parts.hostname or ""
        return parts.scheme == "https" and (
            host == urlsplit(self._base_url).hostname or host.endswith(_MERAKI_DOMAINS)
        )

    def _rebuild_auth(
        self,
        prepared_request: requests.PreparedRequest,
        response: requests.Response,
    ) -> None:
        if not self._is_trusted(prepared_request.url or ""):
            self._default_rebuild_auth(prepared_request, response)

    def _fetch_page(
        self, resource: str, kwargs: dict[str, Any], cursor: Any
    ) -> tuple[list[dict[str, Any]], Any]:
        if resource in _NETWORK_PATHS:
            return self._fetch_network_page(resource, kwargs, cursor)
        if resource == "organizations":
            self._check_kwargs(resource, kwargs, set())
            url = cursor or f"{self._base_url}/organizations"
            response = self._get(url)
            return response.json(), self._next_url(response)
        return self._fetch_organization_page(resource, kwargs, cursor)

    def _check_kwargs(
        self, resource: str, kwargs: dict[str, Any], allowed: set[str]
    ) -> None:
        unknown = sorted(set(kwargs) - allowed)
        if unknown:
            raise ValueError(f"Unsupported arguments for '{resource}': {unknown}")

    def _organizations(self, kwargs: dict[str, Any]) -> list[dict[str, Any]]:
        """Organisations in scope that allow API access."""
        wanted = kwargs.get("organization_ids")
        organizations = []
        for organization in self._get_raw("organizations", {}):
            if wanted is not None and organization["id"] not in wanted:
                continue
            if (organization.get("api") or {}).get("enabled") is False:
                logger.warning(
                    "skipping organisation with API access disabled: %s",
                    organization["id"],
                    extra={"source": "meraki"},
                )
                continue
            organizations.append(organization)
        return organizations

    def _fetch_organization_page(
        self, resource: str, kwargs: dict[str, Any], cursor: Any
    ) -> tuple[list[dict[str, Any]], Any]:
        self._check_kwargs(
            resource, kwargs, _QUERY_KWARGS[resource] | {"organization_ids"}
        )
        organizations = self._organizations(kwargs)
        index, url = cursor if cursor is not None else (0, None)
        if index >= len(organizations):
            return [], None
        organization = organizations[index]

        params = None
        if url is None:
            url = self._base_url + _ORGANIZATION_PATHS[resource].format(
                id=organization["id"]
            )
            params = {
                f"{key}[]" if key in _ARRAY_PARAMS else key: value
                for key, value in kwargs.items()
                if key != "organization_ids"
            }
        response = self._get(url, params=params)

        payload = response.json()
        records = payload if isinstance(payload, list) else [payload]
        for record in records:
            record["_organization_id"] = organization["id"]
            record["_organization_name"] = organization.get("name")

        next_url = self._next_url(response)
        if next_url is not None:
            return records, (index, next_url)
        if index + 1 < len(organizations):
            return records, (index + 1, None)
        return records, None

    def _fetch_network_page(
        self, resource: str, kwargs: dict[str, Any], cursor: Any
    ) -> tuple[list[dict[str, Any]], Any]:
        if cursor is not None:
            return [], None  # entire fan-out already completed on first call
        self._check_kwargs(
            resource, kwargs, {"organization_ids", "network_ids", "max_workers"}
        )
        network_kwargs = {
            key: value for key, value in kwargs.items() if key == "organization_ids"
        }
        product_type = _NETWORK_PATHS[resource][1]
        wanted = kwargs.get("network_ids")
        networks = {
            network["id"]: network
            for network in self._get_raw("networks", network_kwargs)
            if product_type in (network.get("productTypes") or [])
            and (wanted is None or network["id"] in wanted)
        }
        if not networks:
            return [], None

        max_workers = kwargs.get("max_workers", _DEFAULT_MAX_WORKERS)
        records = self._resumable_fanout(
            resource,
            list(networks),
            lambda network_id: self._fetch_network(resource, networks[network_id]),
            max(1, min(max_workers, len(networks))),
        )
        return records, None

    def _fetch_network(
        self, resource: str, network: dict[str, Any]
    ) -> list[dict[str, Any]]:
        url = self._base_url + _NETWORK_PATHS[resource][0].format(id=network["id"])
        try:
            payload = self._get(url).json()
        except _BadRequest as exc:
            if resource not in _LICENSED_RESOURCES:
                raise
            logger.warning(
                "%s unavailable for network %s: %s",
                resource,
                network["id"],
                exc,
                extra={"source": "meraki"},
            )
            payload = {"_error": str(exc)}

        if resource == "appliance_firewall_rules":
            records = payload.get("rules") or []
            for number, rule in enumerate(records, start=1):
                rule["_rule_number"] = number
        elif isinstance(payload, list):
            records = payload
        else:
            records = [payload]

        for record in records:
            record["_organization_id"] = network.get("_organization_id")
            record["_organization_name"] = network.get("_organization_name")
            record["_network_id"] = network["id"]
            record["_network_name"] = network.get("name")
        return records

    def _next_url(self, response: requests.Response) -> str | None:
        url = response.links.get("next", {}).get("url")
        if url is not None and not self._is_trusted(url):
            raise RuntimeError(
                f"Refusing to follow pagination link to untrusted host "
                f"'{urlsplit(url).hostname}'"
            )
        return url

    def _get(self, url: str, params: dict[str, Any] | None = None) -> requests.Response:
        response = self._session.get(url, params=params, timeout=_TIMEOUT_SECONDS)
        if response.status_code == 429:
            retry_after = response.headers.get("Retry-After")
            raise RateLimitedSignal(
                retry_after=float(retry_after) if retry_after else None
            )
        if response.status_code == 401:
            raise UnauthorizedSignal()
        if response.status_code >= 400:
            detail = f"HTTP {response.status_code}: {response.text[:500]}"
            if response.status_code == 403:
                raise PermissionDeniedSignal(detail)
            if response.status_code == 400:
                raise _BadRequest(detail, response=response)
            raise requests.HTTPError(detail, response=response)
        return response
