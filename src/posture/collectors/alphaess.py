"""AlphaESS solar and battery collector.

Raw ``requests`` against the AlphaESS Open API
(``https://openapi.alphaess.com/api``), no vendor SDK. There is no token:
every request is signed with ``SHA512(app_id + app_secret + timestamp)``.

Every response is HTTP 200 with a ``{"code", "msg", "expMsg", "data"}``
envelope, so failures (including "too fast", code 6053) are read from
``code``. The API asks for at least 10 seconds between calls, so requests
are paced here rather than left to hit that limit.

``timezone`` is optional config (an IANA name such as ``Australia/Sydney``),
defaulting to ``UTC``.
``uploadTime`` is the system's local wall-clock time with no offset, and
posture treats a naive timestamp as UTC, so the offset is attached here.
The hour repeated when daylight saving ends is read as its first occurrence.

Resources:

- ``systems`` - one row per inverter/battery system bound to the developer
  account (``getEssList``).
- ``power`` - one row per system per sample, about every 5 minutes
  (``getOneDayPowerBySn``). The endpoint returns one day, so each system/day
  is its own call and page. Bare ``collect("power")`` returns the last 31
  days including today. Override with ``days=<n>``, or ``start_date`` and
  optionally ``end_date`` (``YYYY-MM-DD``, inclusive). A day with no data
  contributes no rows. Power is in watts and ``cbat`` is the battery charge
  in percent; a negative ``pbat`` is the battery charging.
- ``live`` - one row per system, the current reading (``getLastPowerData``).
  Takes no kwargs. The response has no timestamp (use ``_collected_at``) or
  serial number (``sys_sn`` is added here). ``pgrid`` is positive when
  importing from the grid and negative when exporting.
- ``daily_energy`` - one row per system per day, in kWh
  (``getOneDateEnergyBySn``), with the same date kwargs and default as
  ``power``. A day with no history comes back as zeros, not as no row, and
  is kept as sent. ``theDate`` is a calendar date, stored as midnight UTC so
  the date does not shift.

**Live-verified** against one system (2026-12-30): all four resources, the
local time of ``uploadTime``, and the responses for dates with no history.
"""

from __future__ import annotations

import hashlib
import time
from datetime import date, datetime, timedelta
from typing import Any, ClassVar
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from posture.base import Collector, RateLimitedSignal
from posture.exceptions import AuthenticationError

_BASE_URL = "https://openapi.alphaess.com/api"
_MIN_REQUEST_INTERVAL_SECONDS = 10.0
_DEFAULT_DAYS = 31
_TOO_FAST_CODE = 6053
# Timestamp, signature, appId and IP allow-list rejections.
_AUTH_CODES = frozenset({6006, 6007, 6009, 6010, 6011, 6012})
_UPLOAD_TIME_FORMAT = "%Y-%m-%d %H:%M:%S"
_DATE_KWARGS = frozenset({"days", "start_date", "end_date"})
# Resources fetched one system/day per call.
_DATED_PATHS = {
    "power": "/getOneDayPowerBySn",
    "daily_energy": "/getOneDateEnergyBySn",
}

MANIFEST: dict[str, dict[str, Any]] = {
    "systems": {
        "endpoint": "/getEssList",
        "columns": {
            "sys_sn": ("sysSn", "str"),
            "inverter_model": ("minv", "str"),
            "battery_model": ("mbat", "str"),
            "inverter_power_kw": ("poinv", "float"),
            "pv_power_kw": ("popv", "float"),
            "battery_capacity_kwh": ("cobat", "float"),
            "battery_remaining_capacity_kwh": ("surplusCobat", "float"),
            "usable_capacity_percent": ("usCapacity", "float"),
            "ems_status": ("emsStatus", "str"),
        },
    },
    "power": {
        "requires": "systems",
        "endpoint": "/getOneDayPowerBySn",
        "columns": {
            "sys_sn": ("sysSn", "str"),
            "upload_time": ("uploadTime", "datetime"),
            "ppv": ("ppv", "float"),
            "load": ("load", "float"),
            "pbat": ("pbat", "float"),
            "cbat": ("cbat", "float"),
            "feed_in": ("feedIn", "float"),
            "grid_charge": ("gridCharge", "float"),
            "pcharging_pile": ("pchargingPile", "float"),
        },
    },
    "live": {
        "requires": "systems",
        "endpoint": "/getLastPowerData",
        "columns": {
            "sys_sn": ("sysSn", "str"),
            "ppv": ("ppv", "float"),
            "ppv1": ("ppvDetail.ppv1", "float"),
            "ppv2": ("ppvDetail.ppv2", "float"),
            "ppv3": ("ppvDetail.ppv3", "float"),
            "ppv4": ("ppvDetail.ppv4", "float"),
            "pmeter_dc": ("ppvDetail.pmeterDc", "float"),
            "pload": ("pload", "float"),
            "soc": ("soc", "float"),
            "pgrid": ("pgrid", "float"),
            "pmeter_l1": ("pgridDetail.pmeterL1", "float"),
            "pmeter_l2": ("pgridDetail.pmeterL2", "float"),
            "pmeter_l3": ("pgridDetail.pmeterL3", "float"),
            "pbat": ("pbat", "float"),
            "preal_l1": ("prealL1", "float"),
            "preal_l2": ("prealL2", "float"),
            "preal_l3": ("prealL3", "float"),
            "pev": ("pev", "float"),
            "ev1_power": ("pevDetail.ev1Power", "float"),
            "ev2_power": ("pevDetail.ev2Power", "float"),
            "ev3_power": ("pevDetail.ev3Power", "float"),
            "ev4_power": ("pevDetail.ev4Power", "float"),
        },
    },
    "daily_energy": {
        "requires": "systems",
        "endpoint": "/getOneDateEnergyBySn",
        "columns": {
            "sys_sn": ("sysSn", "str"),
            "the_date": ("theDate", "datetime"),
            "epv": ("epv", "float"),
            "e_input": ("eInput", "float"),
            "e_output": ("eOutput", "float"),
            "e_charge": ("eCharge", "float"),
            "e_discharge": ("eDischarge", "float"),
            "e_grid_charge": ("eGridCharge", "float"),
            "e_charging_pile": ("eChargingPile", "float"),
        },
    },
}


class AlphaessCollector(Collector):
    env_prefix = "ALPHAESS"
    display_name = "AlphaESS"
    manifest = MANIFEST
    config_keys: ClassVar[dict[str, bool]] = {
        "app_id": True,
        "app_secret": True,
        "timezone": False,
    }

    def __init__(
        self, config: dict[str, Any] | None = None, *, record_limit: int | None = None
    ) -> None:
        super().__init__(config, record_limit=record_limit)
        name = self._config.get("timezone") or "UTC"
        try:
            self._timezone = ZoneInfo(name)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError(
                f"ALPHAESS_TIMEZONE '{name}' is not a known "
                "time zone; use a name such as 'Australia/Sydney'"
            ) from exc
        self._last_request_at: float | None = None

    def _authenticate(self) -> None:
        self._session.headers["appId"] = self._config["app_id"]

    def _fetch_page(
        self, resource: str, kwargs: dict[str, Any], cursor: Any
    ) -> tuple[list[dict[str, Any]], Any]:
        allowed = _DATE_KWARGS if resource in _DATED_PATHS else frozenset()
        unknown = sorted(set(kwargs) - allowed)
        if unknown:
            raise ValueError(f"Unknown kwargs for '{resource}': {unknown}")
        if resource == "systems":
            return self._get("/getEssList") or [], None
        if resource == "live":
            return self._fetch_live_page(cursor or 0)
        return self._fetch_dated_page(resource, kwargs, cursor or 0)

    def _fetch_live_page(self, index: int) -> tuple[list[dict[str, Any]], int | None]:
        systems = self._get_raw("systems", {})
        if index >= len(systems):
            return [], None
        serial = systems[index]["sysSn"]
        reading = self._get("/getLastPowerData", params={"sysSn": serial})
        records = [{**reading, "sysSn": serial}] if reading else []
        next_index = index + 1
        return records, next_index if next_index < len(systems) else None

    def _fetch_dated_page(
        self, resource: str, kwargs: dict[str, Any], index: int
    ) -> tuple[list[dict[str, Any]], int | None]:
        days = self._requested_days(kwargs)
        targets = [
            (system["sysSn"], day)
            for system in self._get_raw("systems", {})
            for day in days
        ]
        if index >= len(targets):
            return [], None
        serial, day = targets[index]
        data = self._get(
            _DATED_PATHS[resource],
            params={"sysSn": serial, "queryDate": day.isoformat()},
        )
        if resource == "power":
            records = data or []
            for record in records:
                record["uploadTime"] = self._with_offset(record.get("uploadTime"))
        else:
            records = [data] if data else []
        next_index = index + 1
        return records, next_index if next_index < len(targets) else None

    def _requested_days(self, kwargs: dict[str, Any]) -> list[date]:
        today = datetime.now(self._timezone).date()
        if "start_date" in kwargs or "end_date" in kwargs:
            if "days" in kwargs or "start_date" not in kwargs:
                raise ValueError("pass either days, or start_date with end_date")
            start = date.fromisoformat(str(kwargs["start_date"]))
            end = date.fromisoformat(str(kwargs.get("end_date", today)))
        else:
            end = today
            start = end - timedelta(days=int(kwargs.get("days", _DEFAULT_DAYS)) - 1)
        if start > end:
            raise ValueError(f"empty date range: {start} to {end}")
        return [start + timedelta(days=n) for n in range((end - start).days + 1)]

    def _with_offset(self, value: Any) -> Any:
        """Attach the system's UTC offset to a local ``uploadTime``. Anything
        unexpected is returned as is, for parse() to warn about."""
        try:
            local = datetime.strptime(value, _UPLOAD_TIME_FORMAT)
        except (TypeError, ValueError):
            return value
        return local.replace(tzinfo=self._timezone).isoformat()

    def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        if self._last_request_at is not None:
            wait = self._last_request_at + _MIN_REQUEST_INTERVAL_SECONDS
            time.sleep(max(0.0, wait - time.monotonic()))
        stamp = str(int(time.time()))
        signed = f"{self._config['app_id']}{self._config['app_secret']}{stamp}"
        headers = {
            "timeStamp": stamp,
            "sign": hashlib.sha512(signed.encode()).hexdigest(),
        }
        self._last_request_at = time.monotonic()
        response = self._session.get(
            _BASE_URL + path, params=params, headers=headers, timeout=60
        )
        response.raise_for_status()
        body = response.json()
        code = body.get("code")
        if code == 200:
            return body.get("data")
        if code == _TOO_FAST_CODE:
            raise RateLimitedSignal(retry_after=_MIN_REQUEST_INTERVAL_SECONDS)
        detail = f"AlphaESS code {code}: {body.get('expMsg') or body.get('msg')}"
        if code in _AUTH_CODES:
            raise AuthenticationError(detail, source="alphaess")
        raise RuntimeError(detail)
