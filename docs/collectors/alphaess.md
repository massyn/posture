# AlphaESS

For anyone collecting from AlphaESS: the configuration it needs and the columns of each table.

[Back to the index](index.md)

## Environment variables

| Config key | Environment variable |
| --- | --- |
| `app_id` | `ALPHAESS_APP_ID` |
| `app_secret` | `ALPHAESS_APP_SECRET` |

### Optional

| Config key | Environment variable |
| --- | --- |
| `timezone` | `ALPHAESS_TIMEZONE` |

## Example

```python
from posture import CCM

ccm = CCM("alphaess")  # credentials from ALPHAESS_APP_ID, ALPHAESS_APP_SECRET
df = ccm.collect("daily_energy")
df = ccm.collect("live")
df = ccm.collect("power")
df = ccm.collect("systems")
```

## Example: export every table to CSV

```python
from pathlib import Path

from posture import CCM

ccm = CCM("alphaess")  # credentials from ALPHAESS_APP_ID, ALPHAESS_APP_SECRET

output_dir = Path("output")
output_dir.mkdir(exist_ok=True)

for table in ccm.tables():
    df = ccm.collect(table)
    df.to_csv(output_dir / f"{table}.csv", index=False)
```

## Tables

- [daily_energy](#daily_energy)
- [live](#live)
- [power](#power)
- [systems](#systems)

### daily_energy

| Column | Type |
| --- | --- |
| `sys_sn` | `str` |
| `the_date` | `datetime` |
| `epv` | `float` |
| `e_input` | `float` |
| `e_output` | `float` |
| `e_charge` | `float` |
| `e_discharge` | `float` |
| `e_grid_charge` | `float` |
| `e_charging_pile` | `float` |

### live

| Column | Type |
| --- | --- |
| `sys_sn` | `str` |
| `ppv` | `float` |
| `ppv1` | `float` |
| `ppv2` | `float` |
| `ppv3` | `float` |
| `ppv4` | `float` |
| `pmeter_dc` | `float` |
| `pload` | `float` |
| `soc` | `float` |
| `pgrid` | `float` |
| `pmeter_l1` | `float` |
| `pmeter_l2` | `float` |
| `pmeter_l3` | `float` |
| `pbat` | `float` |
| `preal_l1` | `float` |
| `preal_l2` | `float` |
| `preal_l3` | `float` |
| `pev` | `float` |
| `ev1_power` | `float` |
| `ev2_power` | `float` |
| `ev3_power` | `float` |
| `ev4_power` | `float` |

### power

| Column | Type |
| --- | --- |
| `sys_sn` | `str` |
| `upload_time` | `datetime` |
| `ppv` | `float` |
| `load` | `float` |
| `pbat` | `float` |
| `cbat` | `float` |
| `feed_in` | `float` |
| `grid_charge` | `float` |
| `pcharging_pile` | `float` |

### systems

| Column | Type |
| --- | --- |
| `sys_sn` | `str` |
| `inverter_model` | `str` |
| `battery_model` | `str` |
| `inverter_power_kw` | `float` |
| `pv_power_kw` | `float` |
| `battery_capacity_kwh` | `float` |
| `battery_remaining_capacity_kwh` | `float` |
| `usable_capacity_percent` | `float` |
| `ems_status` | `str` |

