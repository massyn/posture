# AlphaESS credential setup

[Back to the AlphaESS collector page](../collectors/alphaess.md)

AlphaESS issues a developer AppID and AppSecret through its
[Open API portal](https://open.alphaess.com/). Every request is signed with them.
The same credential can also change battery charge settings through the API, so
treat the secret as sensitive. posture only reads.

## Create the credential

1. Register a free account at <https://open.alphaess.com/> and sign in.
2. Copy the Developer ID (AppID) and Developer Secret (AppSecret) from
   **Development Management**, **Developer Information**.
3. Bind your system to the account in the portal, using its serial number and
   the check code from the device label or your installer. A verification code
   is emailed to the system owner.

## Record the credentials

| Value | Config key | Environment variable |
| --- | --- | --- |
| Developer ID | `app_id` | `ALPHAESS_APP_ID` |
| Developer Secret | `app_secret` | `ALPHAESS_APP_SECRET` |
| Time zone of the system (optional) | `timezone` | `ALPHAESS_TIMEZONE` |

The time zone is an IANA name such as `Australia/Sydney`, and defaults to `UTC`.
AlphaESS reports power history in local time without an offset, so leaving it
unset for a system that is not on UTC stores `upload_time` shifted by the
system's offset.

## Check it worked

```python
from posture import CCM

ccm = CCM("alphaess")
print(ccm.collect("live"))
```

A row per system means the credential works. See the
[AlphaESS collector page](../collectors/alphaess.md) for the other tables.

## Collecting history

`power` (a reading about every 5 minutes) and `daily_energy` (kWh per day) return
the last 31 days unless you pass `days`, or `start_date` and `end_date`:

```python
ccm.collect("power", days=30)
ccm.collect("daily_energy", start_date="2026-12-01", end_date="2026-12-29")
```

Each day is one call per system, spaced 10 seconds apart to respect the API
limit, so a year takes about an hour.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `IncompleteCollection` mentioning code 6007 | The AppID or AppSecret is wrong. | Copy both again from the portal. |
| Code 6006 | The machine's clock is more than 5 minutes out. | Correct the clock. |
| Code 6009 | An IP allow-list is set in the portal. | Add your address, or clear the list. |
| Code 6005 | The system is not bound to this AppID. | Bind it (step 3). |
| Empty `systems` table | No system is bound to the account. | Bind it (step 3). |
| Zeros in `daily_energy` | The system has no history for that date. | Choose a later start date. |
