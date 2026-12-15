"""Smoke test: pull one row per table with the Salesforce collector.

Needs SALESFORCE_CONSUMER_KEY, SALESFORCE_CONSUMER_SECRET and SALESFORCE_DOMAIN
in the environment or .env. Never prints secrets or record contents.

    python scripts/smoke_salesforce_oauth.py
"""

from __future__ import annotations

import sys

from posture import CCM
from posture.exceptions import PostureError


def main() -> int:
    ccm = CCM("salesforce", record_limit=1)
    failures = 0
    for table in ccm.tables():
        try:
            rows = len(ccm.collect(table))
        except PostureError as exc:
            failures += 1
            print(f"FAIL {table}: {exc}")
        else:
            print(f"OK   {table}: {rows} row(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
