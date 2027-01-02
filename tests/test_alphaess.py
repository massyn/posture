import hashlib
import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest
import responses

from posture import CCM
from posture.exceptions import IncompleteCollection

FIXTURES = Path(__file__).parent / "fixtures" / "alphaess"
SYSTEMS_URL = "https://openapi.alphaess.com/api/getEssList"
POWER_URL = "https://openapi.alphaess.com/api/getOneDayPowerBySn"
LIVE_URL = "https://openapi.alphaess.com/api/getLastPowerData"
ENERGY_URL = "https://openapi.alphaess.com/api/getOneDateEnergyBySn"
CONFIG = {"app_id": "app", "app_secret": "shh", "timezone": "Australia/Sydney"}


@pytest.fixture(autouse=True)
def _no_sleep(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("time.sleep", lambda _seconds: None)


def _fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text())


def _query_dates() -> list[str]:
    return [
        parse_qs(urlparse(call.request.url).query)["queryDate"][0]
        for call in responses.calls
        if call.request.url.startswith(POWER_URL)
    ]


@responses.activate
def test_systems_request_is_signed() -> None:
    responses.add(responses.GET, SYSTEMS_URL, json=_fixture("systems.json"))

    df = CCM("alphaess", CONFIG).collect("systems")

    assert list(df["sys_sn"]) == ["AL0000000000001"]
    headers = responses.calls[0].request.headers
    expected = hashlib.sha512(f"appshh{headers['timeStamp']}".encode()).hexdigest()
    assert headers["appId"] == "app"
    assert headers["sign"] == expected


@responses.activate
def test_power_fetches_each_day_and_converts_local_time_to_utc() -> None:
    responses.add(responses.GET, SYSTEMS_URL, json=_fixture("systems.json"))
    responses.add(responses.GET, POWER_URL, json=_fixture("power.json"))
    responses.add(responses.GET, POWER_URL, json={"code": 200, "data": []})

    df = CCM("alphaess", CONFIG).collect(
        "power", start_date="2026-12-29", end_date="2026-12-30"
    )

    assert _query_dates() == ["2026-12-29", "2026-12-30"]
    assert len(df) == 2
    # Sydney is UTC+11 in December.
    assert str(df.loc[0, "upload_time"]) == "2026-12-29 02:24:55+00:00"
    assert df.loc[0, "pbat"] == -3137.0


@responses.activate
def test_power_defaults_to_31_days() -> None:
    responses.add(responses.GET, SYSTEMS_URL, json=_fixture("systems.json"))
    responses.add(responses.GET, POWER_URL, json={"code": 200, "data": []})

    df = CCM("alphaess", CONFIG).collect("power")

    assert len(set(_query_dates())) == 31
    assert df.empty


@responses.activate
def test_live_flattens_detail_and_adds_the_serial() -> None:
    responses.add(responses.GET, SYSTEMS_URL, json=_fixture("systems.json"))
    responses.add(responses.GET, LIVE_URL, json=_fixture("live.json"))

    df = CCM("alphaess", CONFIG).collect("live")

    assert df.loc[0, "sys_sn"] == "AL0000000000001"
    assert df.loc[0, "ppv2"] == 1873.0
    assert df.loc[0, "pbat"] == -2633.0


@responses.activate
def test_daily_energy_keeps_the_calendar_date() -> None:
    responses.add(responses.GET, SYSTEMS_URL, json=_fixture("systems.json"))
    responses.add(responses.GET, ENERGY_URL, json=_fixture("daily_energy.json"))

    df = CCM("alphaess", CONFIG).collect("daily_energy", days=1)

    assert str(df.loc[0, "the_date"]) == "2026-12-29 00:00:00+00:00"
    assert df.loc[0, "e_input"] == 22.08


@responses.activate
def test_too_fast_code_is_retried() -> None:
    responses.add(responses.GET, SYSTEMS_URL, json={"code": 6053, "data": None})
    responses.add(responses.GET, SYSTEMS_URL, json=_fixture("systems.json"))

    ccm = CCM("alphaess", CONFIG)

    assert len(ccm.collect("systems")) == 1
    assert ccm.report("systems")["rate_limited_count"] == 1


@responses.activate
def test_error_code_raises_without_leaking_the_secret() -> None:
    responses.add(
        responses.GET, SYSTEMS_URL, json={"code": 6007, "msg": "Sign check error"}
    )

    ccm = CCM("alphaess", CONFIG)

    with pytest.raises(IncompleteCollection, match="6007") as raised:
        ccm.collect("systems")

    assert "shh" not in str(raised.value)


@responses.activate
@pytest.mark.parametrize(
    "kwargs",
    [{"days": 1, "start_date": "2026-12-01"}, {"end_date": "2026-12-01"}, {"x": 1}],
)
def test_power_rejects_bad_kwargs(kwargs: dict) -> None:
    responses.add(responses.GET, SYSTEMS_URL, json=_fixture("systems.json"))

    ccm = CCM("alphaess", CONFIG)

    with pytest.raises(IncompleteCollection):
        ccm.collect("power", **kwargs)


@responses.activate
@pytest.mark.parametrize(
    ("extra", "env"), [({}, None), ({"timezone": ""}, None), ({}, "")]
)
def test_timezone_defaults_to_utc(
    monkeypatch: pytest.MonkeyPatch, extra: dict, env: str | None
) -> None:
    monkeypatch.delenv("ALPHAESS_TIMEZONE", raising=False)
    if env is not None:
        monkeypatch.setenv("ALPHAESS_TIMEZONE", env)
    responses.add(responses.GET, SYSTEMS_URL, json=_fixture("systems.json"))
    responses.add(responses.GET, POWER_URL, json=_fixture("power.json"))

    ccm = CCM("alphaess", {"app_id": "app", "app_secret": "shh", **extra})
    df = ccm.collect("power", start_date="2026-12-29", end_date="2026-12-29")

    assert str(df.loc[0, "upload_time"]) == "2026-12-29 13:24:55+00:00"


def test_unknown_timezone_fails_at_construction() -> None:
    with pytest.raises(ValueError, match="ALPHAESS_TIMEZONE"):
        CCM("alphaess", {**CONFIG, "timezone": "Mars/Olympus"})
