from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from posture import CCM
from posture.exceptions import AuthenticationError

FIXTURES = Path(__file__).parent / "fixtures" / "salesforce"

_CONFIG = {
    "consumer_key": "key",
    "consumer_secret": "secret",
    "domain": "acme",
}


def test_domain_query_built_from_manifest_and_run_via_query() -> None:
    fake_sf = MagicMock()
    fake_sf.query.return_value = {
        "totalSize": 1,
        "done": True,
        "records": [{"Id": "001", "Name": "example.com", "Active__c": True}],
    }

    with patch("simple_salesforce.Salesforce", return_value=fake_sf) as fake_ctor:
        ccm = CCM("salesforce", _CONFIG)
        df = ccm.collect("domain__c")

    fake_ctor.assert_called_once_with(
        consumer_key="key",
        consumer_secret="secret",
        domain="acme.my",
    )
    fake_sf.query.assert_called_once_with("select Id,Name,Active__c from domain__c")
    assert len(df) == 1
    assert df.loc[0, "id"] == "001"
    assert df.loc[0, "active__c"] == True


def test_pagination_follows_next_records_url() -> None:
    fake_sf = MagicMock()
    fake_sf.query.return_value = {
        "totalSize": 2,
        "done": False,
        "nextRecordsUrl": "/services/data/v60.0/query/01g-2000",
        "records": [{"Id": "001", "Name": "a"}],
    }
    fake_sf.query_more.return_value = {
        "totalSize": 2,
        "done": True,
        "records": [{"Id": "002", "Name": "b"}],
    }

    with patch("simple_salesforce.Salesforce", return_value=fake_sf):
        ccm = CCM("salesforce", _CONFIG)
        df = ccm.collect("krow__location__c")

    fake_sf.query_more.assert_called_once_with(
        "/services/data/v60.0/query/01g-2000", identifier_is_url=True
    )
    assert len(df) == 2
    assert ccm.report("krow__location__c")["pages"] == 2


def test_authentication_error_on_bad_credentials() -> None:
    with patch("simple_salesforce.Salesforce", side_effect=Exception("INVALID_LOGIN")):
        ccm = CCM("salesforce", _CONFIG)
        try:
            ccm.collect("domain__c")
            assert False, "expected AuthenticationError"
        except AuthenticationError:
            pass


@pytest.mark.parametrize(
    ("configured", "expected"),
    [
        ("acme", "acme.my"),
        ("acme.my", "acme.my"),
        ("acme.my.salesforce.com", "acme.my"),
        ("https://Acme.my.salesforce.com/", "acme.my"),
        ("acme--uat.sandbox", "acme--uat.sandbox.my"),
    ],
)
def test_domain_is_normalised_to_my_domain(configured: str, expected: str) -> None:
    fake_sf = MagicMock()
    fake_sf.query.return_value = {"totalSize": 0, "done": True, "records": []}

    with patch("simple_salesforce.Salesforce", return_value=fake_sf) as fake_ctor:
        CCM("salesforce", {**_CONFIG, "domain": configured}).collect("domain__c")

    assert fake_ctor.call_args.kwargs["domain"] == expected


@pytest.mark.parametrize("domain", ["login", "test", "test.salesforce.com", "a b"])
def test_shared_or_malformed_domain_is_rejected(domain: str) -> None:
    with patch("simple_salesforce.Salesforce") as fake_ctor:
        ccm = CCM("salesforce", {**_CONFIG, "domain": domain})
        with pytest.raises(AuthenticationError):
            ccm.collect("domain__c")

    fake_ctor.assert_not_called()


def test_tables_lists_manifest_resources() -> None:
    ccm = CCM("salesforce", _CONFIG)
    assert set(ccm.tables()) == set(ccm.manifest)


def test_custom_schema_file_overrides_default_manifest() -> None:
    fake_sf = MagicMock()
    fake_sf.query.return_value = {
        "totalSize": 1,
        "done": True,
        "records": [{"Id": "001", "Widget_Name__c": "Sprocket"}],
    }

    with patch("simple_salesforce.Salesforce", return_value=fake_sf):
        ccm = CCM(
            "salesforce",
            {**_CONFIG, "schema_file": str(FIXTURES / "custom_schema.json")},
        )

        assert "widget__c" in ccm.manifest
        assert "domain__c" not in ccm.manifest

        df = ccm.collect("widget__c")

    fake_sf.query.assert_called_once_with("select Id,Widget_Name__c from widget__c")
    assert len(df) == 1
    assert df.loc[0, "widget_name__c"] == "Sprocket"
