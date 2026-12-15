"""Salesforce collector.

Uses ``simple_salesforce`` (an approved SDK exception — see the dependencies
rule in ``docs/ARCHITECTURE.md``). Auth is the OAuth2 client credentials flow:
a connected app's consumer key and secret, exchanged at the org's My Domain
host for a token that acts as the app's "Run As" user. No username, password or
security token is involved.

Unlike every other collector here, resources aren't hand-written per endpoint:
``salesforce.json`` declares one entry per Salesforce object as a flat
``{field_name: type}`` map, and the manifest — including the SOQL query — is
built from that file at import time. Adding a new object means editing the
JSON, not this module.

Pagination is Salesforce's ``nextRecordsUrl`` scheme, driven via
``Salesforce.query()`` / ``Salesforce.query_more()``.

Resources: one per top-level key in ``salesforce.json``.

Dependencies
------------
    pip install "posture[salesforce]"
"""

from __future__ import annotations

import json
import re
from importlib.resources import files
from pathlib import Path
from typing import Any, ClassVar
from urllib.parse import urlsplit

from posture.base import Collector, RateLimitedSignal, UnauthorizedSignal
from posture.exceptions import AuthenticationError


def _load_manifest(schema_json: str) -> dict[str, dict[str, Any]]:
    tables: dict[str, dict[str, str]] = json.loads(schema_json)
    manifest: dict[str, dict[str, Any]] = {}
    for table, fields in tables.items():
        query = f"select {','.join(fields)} from {table}"
        manifest[table] = {
            "query": query,
            "columns": {
                field.lower(): (field, dtype) for field, dtype in fields.items()
            },
        }
    return manifest


MANIFEST: dict[str, dict[str, Any]] = _load_manifest(
    # importlib.resources rather than Path(__file__): zip-safe, e.g. when
    # posture is imported from a Snowflake stage.
    files("posture.collectors")
    .joinpath("salesforce.json")
    .read_text()
)


def _my_domain(value: str) -> str:
    """Reduce any way of writing an org's My Domain to ``<name>.my``.

    Accepts "acme", "acme.my", "acme.my.salesforce.com" or the full URL.
    """
    host = urlsplit(value).netloc or value.strip().strip("/")
    name = host.lower().removesuffix(".salesforce.com").removesuffix(".my")
    # The shared login hosts can't identify an org, which this flow requires.
    if name in ("login", "test") or not re.fullmatch(r"[a-z0-9.-]+", name):
        raise AuthenticationError(
            f"{value!r} is not a Salesforce My Domain",
            source="salesforce",
            hint="set SALESFORCE_DOMAIN to your org's My Domain name, "
            'e.g. "acme" for acme.my.salesforce.com',
        )
    return f"{name}.my"


class SalesforceCollector(Collector):
    env_prefix = "SALESFORCE"
    display_name = "Salesforce"
    manifest = MANIFEST
    config_keys: ClassVar[dict[str, bool]] = {
        "consumer_key": True,
        "consumer_secret": True,
        "domain": True,
        "schema_file": False,
    }

    def __init__(
        self, config: dict[str, Any] | None = None, *, record_limit: int | None = None
    ) -> None:
        super().__init__(config, record_limit=record_limit)
        self._sf: Any = None

        # Unlike every other collector's manifest (fixed per source), this one
        # is generated from salesforce.json. A caller with a different set of
        # Salesforce objects to collect can point at their own schema file
        # instead of editing the one shipped with posture.
        schema_file = self._config.get("schema_file")
        if schema_file:
            self.manifest = _load_manifest(Path(schema_file).read_text())

    def _authenticate(self) -> None:
        try:
            from simple_salesforce import Salesforce
        except ImportError as exc:
            raise ImportError(
                "simple_salesforce is required for the Salesforce collector. "
                'Install it with: pip install "posture[salesforce]"'
            ) from exc

        domain = _my_domain(self._config["domain"])
        try:
            self._sf = Salesforce(
                consumer_key=self._config["consumer_key"],
                consumer_secret=self._config["consumer_secret"],
                domain=domain,
            )
        except Exception as exc:
            raise AuthenticationError(
                "Salesforce rejected the OAuth2 client credentials",
                source="salesforce",
                hint="check SALESFORCE_CONSUMER_KEY/CONSUMER_SECRET/DOMAIN, and that "
                "the app has the client credentials flow enabled with a Run As user",
            ) from exc

    def _fetch_page(
        self, resource: str, kwargs: dict[str, Any], cursor: Any
    ) -> tuple[list[dict[str, Any]], Any]:
        from simple_salesforce.exceptions import (
            SalesforceExpiredSession,
            SalesforceRefusedRequest,
        )

        try:
            if cursor is None:
                result = self._sf.query(self.manifest[resource]["query"])
            else:
                result = self._sf.query_more(cursor, identifier_is_url=True)
        except SalesforceExpiredSession as exc:
            raise UnauthorizedSignal() from exc
        except SalesforceRefusedRequest as exc:
            raise RateLimitedSignal() from exc

        records: list[dict[str, Any]] = result.get("records", [])
        next_cursor = None if result.get("done", True) else result.get("nextRecordsUrl")
        return records, next_cursor
