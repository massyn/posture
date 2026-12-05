# Mailgun

For anyone collecting from Mailgun: the configuration it needs and the columns of each table.

[Back to the index](index.md)

## Environment variables

| Config key | Environment variable |
| --- | --- |
| `api_key` | `MAILGUN_API_KEY` |

### Optional

| Config key | Environment variable |
| --- | --- |
| `region` | `MAILGUN_REGION` |

## Example

```python
from posture import CCM

ccm = CCM("mailgun")  # credentials from MAILGUN_API_KEY
df = ccm.collect("api_keys")
df = ccm.collect("dkim_keys")
df = ccm.collect("domain_tracking")
df = ccm.collect("domains")
df = ccm.collect("ips")
df = ccm.collect("users")
```

## Example: export every table to CSV

```python
from pathlib import Path

from posture import CCM

ccm = CCM("mailgun")  # credentials from MAILGUN_API_KEY

output_dir = Path("output")
output_dir.mkdir(exist_ok=True)

for table in ccm.tables():
    df = ccm.collect(table)
    df.to_csv(output_dir / f"{table}.csv", index=False)
```

## Tables

- [api_keys](#api_keys)
- [dkim_keys](#dkim_keys)
- [domain_tracking](#domain_tracking)
- [domains](#domains)
- [ips](#ips)
- [users](#users)

### api_keys

| Column | Type |
| --- | --- |
| `id` | `str` |
| `description` | `str` |
| `kind` | `str` |
| `role` | `str` |
| `is_disabled` | `bool` |
| `domain_name` | `str` |
| `user_name` | `str` |
| `requestor` | `str` |
| `created_at` | `datetime` |
| `updated_at` | `datetime` |

### dkim_keys

| Column | Type |
| --- | --- |
| `signing_domain` | `str` |
| `selector` | `str` |
| `dns_record` | `json` |

### domain_tracking

| Column | Type |
| --- | --- |
| `domain` | `str` |
| `open_active` | `bool` |
| `open_place_at_the_top` | `bool` |
| `click_active` | `bool` |
| `unsubscribe_active` | `bool` |
| `web_scheme` | `str` |

### domains

| Column | Type |
| --- | --- |
| `id` | `str` |
| `name` | `str` |
| `state` | `str` |
| `type` | `str` |
| `created_at` | `datetime` |
| `is_disabled` | `bool` |
| `require_tls` | `bool` |
| `skip_verification` | `bool` |
| `spam_action` | `str` |
| `message_ttl` | `int` |
| `encrypt_incoming_message` | `bool` |
| `use_automatic_sender_security` | `bool` |
| `wildcard` | `bool` |
| `smtp_login` | `str` |
| `web_prefix` | `str` |
| `web_scheme` | `str` |

### ips

| Column | Type |
| --- | --- |
| `ip` | `str` |
| `dedicated` | `bool` |
| `enabled` | `bool` |
| `is_on_warmup` | `bool` |

### users

| Column | Type |
| --- | --- |
| `id` | `str` |
| `account_id` | `str` |
| `email` | `str` |
| `name` | `str` |
| `role` | `str` |
| `is_master` | `bool` |
| `is_disabled` | `bool` |
| `activated` | `bool` |
| `tfa_enabled` | `bool` |
| `tfa_active` | `bool` |
| `tfa_created_at` | `datetime` |
| `password_updated_at` | `datetime` |

