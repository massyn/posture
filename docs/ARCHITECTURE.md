# posture: architecture and design notes

Runtime-agnostic Python library for CCM (Continuous Control Monitoring) data collection.
The entire contract: **credentials in, DataFrame out.** Runs unchanged in Docker, Airflow,
Databricks. The library never knows or cares where it executes.

```python
from posture import CCM

ccm = CCM("crowdstrike")                          # creds from CROWDSTRIKE_* env vars
ccm = CCM("crowdstrike", {"client_id": "xxx"})    # partial override, rest from env

df = ccm.collect("hosts")                          # always a complete pandas DataFrame
df = ccm.collect("vulnerabilities", filter="status:'open'")   # vendor-dialect kwargs
df = ccm.collect("vulnerabilities", facet=["cve"])  # trim payload: CVE fields only, no remediation
df = ccm.collect("vulnerability_remediations")     # derived resource — no second API call
ccm.flush_cache()                                  # the only cache invalidation

for df in ccm.collect_page("machine_vulnerabilities"):  # one DataFrame per API page
    ...                                                  # bounded memory for large resources
```

This document is the canonical reference for the library's design: the collect/parse
split, the manifest schema, locked design decisions, and the conventions a new collector
must follow. It's aimed at anyone contributing a collector or reviewing one. No
tool-specific context is required.

## Architecture: two phases, hard boundary

```
collect(resource, **kwargs)   # NETWORK: auth, token refresh, endpoint calls, pagination
parse(raw, manifest)          # PURE: flatten, type coercion, derived explosion → df
```

- `collect` owns everything that touches the network, **including pagination** (pagination
  is more HTTP calls; it can never live in parse).
- `parse` is a pure function: raw records + manifest in, df out. No network, no state,
  no side effects. It must be fully testable with fixture JSON and zero mocked HTTP.

## Repo layout (src layout, deliberately)

```
src/posture/
├── __init__.py         # exports CCM + exceptions
├── exceptions.py       # taxonomy below — smallest file, biggest contract
├── base.py             # Collector ABC: session, retry/refresh, pagination scaffold, cache
├── parse.py            # manifest engine, flattener, six types, datetime cascade, derived explosion
└── collectors/
    └── crowdstrike.py  # fetch() + resource manifests — target ~100 lines
tests/
├── fixtures/crowdstrike/   # sanitised real API responses, including ugly cases
├── test_parse.py           # runs entirely offline — most of the suite lives here
└── test_redaction.py       # secrets never appear in logs at ANY level — enforced by test
```

## Locked design decisions (do not relitigate)

1. **One instance per source.** Instance = authenticated session = one point-in-time
   snapshot. Multi-tenant = two instances.
2. **Config resolution:** explicit constructor dict beats env vars, per key. Validate
   config at construction (fail fast, name the env var checked); authenticate lazily on
   first call. `__repr__` redacts secrets (Databricks notebooks auto-repr).
3. **`collect()` returns a complete pandas df, always; `collect_page()` returns one df
   per API page, for resources too large to hold in memory at once.** Pagination is
   internal and invisible to `collect()`; `collect_page()` is the one place it's exposed,
   deliberately, as `for df in ccm.collect_page(resource)`. Both share the same
   all-or-nothing guarantee: if the pull dies mid-pagination after retries, raise
   `IncompleteCollection`. `collect()` returns nothing, and `collect_page()`'s generator
   raises out of the loop the caller is iterating, before any page is treated as final.
   Partial data does not exist in this library's vocabulary: a partial snapshot presented
   as complete is a compliance lie. `collect()` is a thin wrapper: `pd.concat(list(
   collect_page(...)))`. The guarantee covers collection, not paged storage: `write_page()`
   replaces the previous data on the first page and appends the rest, so a failed run
   leaves the pages written so far and the caller must treat that storage as invalid.
   That is the accepted price of bounded memory; `write_storage()` and parquet's
   `write_stream()` stay atomic. Staging and swapping per backend was considered and
   rejected as cost without a known consumer.
4. **kwargs = vendor query dialect** (FQL for Crowdstrike). Always optional: bare
   `collect(resource)` must work. Unknown kwargs raise. Never invent a unified
   cross-vendor filter language. Default filters live in the resource definition.
   Where a collector merges kwargs onto its own default params for the same endpoint,
   kwargs must win. An operator overriding a built-in default is expected, not an edge case.
5. **Credentials never travel through kwargs.** Constructor = "who am I";
   kwargs = "what data do I want".
6. **Snapshot semantics.** Full pull, point in time. No incremental sync, ever.
7. **Token refresh mid-run is a base-class concern.** Crowdstrike OAuth tokens live
   ~30 min; pulls can run hours. Re-auth on 401 / proactive refresh inside the pagination
   loop, at the request level. Retry at request level only, and never restart a stream
   that has already yielded.
8. **Transient connection errors are retried, not fatal.** `ConnectionError`,
   `Timeout`, and `ChunkedEncodingError` get up to 5 retries with a fixed 5s wait,
   at the request level, in the base class. A network blip must not kill an
   otherwise-healthy collection. When retries are exhausted, the underlying exception
   propagates and is wrapped as `IncompleteCollection` same as any other failure.
   This budget is fixed and shared by every collector. If a specific endpoint's
   response is slow (a large unpaginated payload, for example), the fix is a
   longer per-request timeout for that endpoint, not a bigger retry budget.
9. **Session cache:** a resource's raw records are cached only when another resource's
   manifest declares `derived_from` or `requires` it. Everything else streams straight
   from fetch through `parse()`, page by page, and is never cached or held as a whole.
   A cached resource is disk-backed (see `posture/_spill.py`), keyed by
   (resource, frozen kwargs), and replayed back in bounded batches, never as one
   in-memory list, however large the resource. Retained for instance lifetime; NO TTL,
   no cache config. `flush_cache()` is the only invalidation.
10. **Raw `requests` for Crowdstrike, no FalconPy.** Rule: vendor SDKs only when the API
    has bespoke machinery the base class can't generalise (pyTenable's export jobs
    qualify, later, as an extra). Crowdstrike is generic REST, and that pattern is the
    base class's job.
11. **Storage backends take the schema, they don't re-derive it from the DataFrame.**
    A pandas dtype is inferred from the values present, so an all-null column is bare
    `object` on one run and `Int64`/`boolean` on the next once real values arrive. A
    table backend that reads its SQL column types off the dtype (`bigquery`,
    `snowflake`, `postgres`, `duckdb`, `sqlite`) then emits a column-type change on the
    second run that BigQuery and Snowflake reject outright. So `write()` /
    `write_page()` / `write_storage()` take an optional `schema=` (column name to one
    of the six manifest type names), produced by `Collector.column_types(resource)`
    (the manifest's declared types, plus the injected `_collected_at`). Named columns
    get their type from the manifest; columns absent from the map (a backend's own
    `tenancy` / `upload_timestamp`, or extras on a hand-built frame) still fall back to
    dtype inference, and `schema=None` keeps pure inference (the pre-1.2.0 behaviour),
    still correct when a freshly `parse()`d frame is written straight through. The
    manifest is the authority on types; a DataFrame only carries them intact until
    something downstream (a concat with an empty page, a CSV round-trip) flattens the
    nullable dtype back to `object`. The parquet-writing file backends (`parquet`/
    `gcs`/`s3`) apply `schema=` too, via `storage/parquet.py`'s `arrow_schema`. One
    file on its own carries whatever dtype the frame has, but `write_page()` files,
    append-mode daily files and `write_stream()` row groups are read back as one
    dataset (a DuckDB glob, an Athena/BigQuery external table), where a column typed
    `null` in one file and `string` in the next is the same type-flip failure. `csv`/
    `json` store no types and accept-and-ignore it. `json` maps to the same text type as `str` for now; native
    `JSON`/`JSONB`/`VARIANT` columns are a later change.

## Schema: declared manifest per resource (allowlist, not flattener)

```python
"hosts": {
    "endpoint": "...",
    "columns": {
        "device_id":  ("device_id", "str"),
        "last_seen":  ("last_seen", "datetime"),
        "tags":       ("tags", "json"),
        "policy_id":  ("device_policies.prevention.policy_id", "str"),
    },
},
"vulnerability_remediations": {
    "derived_from": "vulnerabilities",
    "record_path": "remediation.entities",
    "columns": {
        "vulnerability_id": ("$parent.id", "str"),
        "remediation_id":   ("id", "str"),
    },
},
```

- Column name to (dotted JSON path, type, optional hints dict). parse plucks named
  leaves: never generic flattening, never dict-valued columns.
- **Six types only:** `str`, `int`, `float`, `bool`, `datetime`, `json`. Nothing else.
- Lists of scalars become a JSON string in the cell. Lists of objects become a derived resource with
  its own grain and a `$parent.` FK. Grain is sacred: one row per host means one row
  per host.
- Empty results return the full declared column set, zero rows.
- The manifest is executable documentation: `ccm.schema("hosts")` returns it.
  `ccm.column_types("hosts")` returns only the declared types as a flat
  `{column: type}` map (plus the injected `_collected_at`), for handing to a storage
  backend as `schema=` (see locked decision #11).
- Allowlist ≠ normalisation: raw vendor field names and semantics. Interpretation
  belongs to the downstream SQL layer, never here.

## Datetime policy

- **Every date a vendor gives us becomes a real datetime. No exceptions.** A
  collector that leaves a known-format date field typed `str` because the format
  is inconvenient (ambiguous, non-ISO, whatever) has not implemented the
  contract. It's implemented a partial one and left the parsing as the
  caller's problem. Type it `datetime` and give `parse.py` what it needs
  (a `format` hint) to parse it correctly. This was gotten wrong once already
  (`precise.py`'s day-first `valid_from`/`valid_to` were shipped as `str` to
  dodge an ambiguous-date bug. The bug was in `parse.py`'s hint priority, not
  a reason to abandon typing the column correctly). Don't repeat it.
- ONE parse function handles all datetime parsing. Output is always tz-aware UTC
  (`datetime64[us, UTC]`), never naive. Localisation is the consumer's problem.
  Microsecond precision matches Arrow/Parquet/BigQuery/Snowflake defaults, avoiding
  unsafe-cast failures downstream on values with no genuine sub-microsecond precision.
- Cascade: epoch by magnitude (10 digits = s, 13 = ms, 16 = µs), then explicit `format`
  hint from the manifest when the column declares one, then the ISO 8601 family otherwise.
  A `format` hint is authoritative, not a last-resort fallback: a collector only
  declares one because the field's format is otherwise ambiguous (e.g. day-first
  `DD/MM/YYYY`, indistinguishable from month-first for any date where both
  components are ≤12). The generic ISO parser would happily "succeed" on such a
  value, silently wrong (day/month swapped), so it must never get first
  refusal at parsing it. Naked timestamps assumed UTC.
- Unparseable values become `NaT` plus a warning carrying resource, column, sample value, count.
  Never raise mid-collection over a bad value; never pass strings through into a
  datetime column. Same coercion policy for bool and numerics.
- Bool exception: `true`/`false`/`unknown` (case-insensitive) are all valid inputs.
  Some vendors (e.g. MDE's `avIs*UpToDate` fields) report a genuine tri-state (the
  device hasn't reported that status yet), not a malformed value. `"unknown"` coerces
  to `None` silently, no warning; only values outside all three states warn.

## Performance: per-item fan-out

Some resources require one network call per item rather than one paginated call per
resource. Intune's `managed_device_detail`, `device_configuration_detail`, and
`attack_simulation_users` are reference cases (a detail lookup per device id, a
per-simulation user-report drain). Run at a real tenant's scale, a serial `for` loop
over these is the dominant cost of the whole collection, and (because these
resources have no cursor to resume from, unlike ordinary pagination) a mid-run
failure used to discard every already-fetched item and restart the entire fan-out
from zero on retry. A live Intune incident (25k+ devices, a token expiring ~71
minutes into the fan-out) turned an 85-minute run into one that re-fetched 6,801
already-completed devices on top of the rest. This is now fixed at the base-class
level; every collector doing per-item fan-out **must** use it.

- Fan out via `Collector._resumable_fanout(resource, ids, fetch_one, max_workers)`
  (`base.py`) rather than hand-rolling a `ThreadPoolExecutor`. It is the base-class
  primitive for this shape, promoted there after the same discard-on-retry bug was
  found independently in eight collectors (intune, github, okta, cloudflare, snyk,
  upguard, whistic, appomni, knowbe4: effectively every fan-out in the codebase).
  It persists per-resource progress (`self._fanout_progress[resource] = {id:
  result}`) across retries of the same `_fetch_page` call: a mid-run exception
  (token expiry, a transient connection error) leaves already-completed ids intact,
  so a retry only re-fetches what's missing instead of starting over. `None` is a
  valid completed result (e.g. a 404 treated as confirmed-missing), not re-fetched
  on retry. `fetch_one` may return a single record or a list of records (for an id
  whose own fetch is itself paginated, e.g. `attack_simulation_users`). Both are
  flattened into the returned list. Progress is cleared automatically once a fan-out
  completes successfully, so it never leaks into an unrelated later call. Worker
  count is still a module constant per collector (the `max_workers` parameter),
  since the right ceiling depends on the vendor's own throttling: 10 in
  `intune.py` (`_MAX_FANOUT_WORKERS`), 5 in `okta.py` (tighter limits), etc.
- `_resumable_fanout` does not fit every shape verbatim. If `fetch_one` needs to
  return something other than a record/list/None (e.g. UpGuard's
  `_fetch_risks_for_hostname`, which returns a `(records, truncated)` tuple to
  support per-vendor truncation tracking and progress logging), hand-roll the same
  pattern directly against `self._fanout_progress[resource]` rather than forcing
  the shape through the helper or reverting to a plain, non-resumable
  `ThreadPoolExecutor`. See `upguard.py::_fetch_vendor_risks_page` for the
  reference shape: skip ids already in progress, write into progress as each
  future completes (not batched into a local list only assembled at the end),
  cancel pending futures and re-raise on `except BaseException`, clear progress on
  success.
- `Collector.__init__` mounts an `HTTPAdapter(pool_maxsize=_HTTP_POOL_MAXSIZE)` on
  the shared session (`base.py`) so concurrent requests from one collector don't
  starve urllib3's connection pool. `_HTTP_POOL_MAXSIZE` must stay >= the largest
  fan-out worker count across all collectors. Bump it whenever a collector's
  fan-out width outgrows it.
- `requests.Session` is safe to share across threads for making calls, so no lock
  is needed around `self._session.get(...)`. Do NOT add locking there.
- Retry/re-auth still stays outside the fan-out: `_request_with_retry` in `base.py`
  wraps the *whole* `_fetch_page` call, so a 401/429 raised by any worker propagates
  up and the entire `_fetch_page` call is retried as one unit. As of
  `_resumable_fanout`, that retry now skips ids already completed rather than
  re-fetching everything. Do not add per-worker retry beyond what a vendor's own
  local backoff needs (e.g. `okta.py`'s per-parent 429 handling in `_drain_scoped`).
  Auth refresh and outer rate-limit handling stay single-threaded in the base
  class.
- New collectors that need this shape use `_resumable_fanout` directly. It is a
  base-class primitive now, not something to reintroduce as a fresh
  `ThreadPoolExecutor` per collector (the anti-overfitting rule no longer applies
  here; this was already promoted after the second, third, ... collector
  demonstrated the identical need).

### URL/endpoint config is normalised, never trusted raw

Any collector whose config includes an operator-supplied base URL/endpoint
(Tenable.sc's `endpoint`, Wiz's `api_endpoint`, SailPoint's `base_url`,
DNSimple's `endpoint`) must declare that key in `url_config_keys` on the
collector class. `Collector._resolve_config` (`base.py`) normalises every
key listed there through `_normalize_url`: a bare host
(`host.example.com`) and a full URL (`https://host.example.com/`) both
collapse to the same shape: explicit `https://`, no trailing slash.
Operators shouldn't have to know which vendor's docs show the scheme and
which don't, and the collector shouldn't guess at request time. `config_keys`
(`base.py`) maps every key a collector accepts to whether it's required
(`{"token": True, "endpoint": False}`), and `catalog()`/the generated docs
read this map directly, so an optional key (e.g. DNSimple's `endpoint`,
which has a default rather than being required) is still documented instead
of being invisible. Resolving an optional key via a raw `os.environ.get(...)`
call in a collector's own `__init__` instead of listing it in `config_keys`
defeats that, so don't do it. A key with a default that still needs
normalising (DNSimple's `endpoint`) applies `self._normalize_url(...)`
explicitly at the point it's set in an overridden `_resolve_config`, since
the generic `url_config_keys` loop only normalises keys already present in
the resolved config. Because normalisation always strips the trailing
slash, path-joining call sites must supply their own separator
(`f"{self._base_url}/{path}"`), not raw concatenation.

### Collector `__init__` overrides must forward `record_limit`

`Collector.__init__` (`base.py`) takes `config` and a keyword-only `record_limit:
int | None = None`, and `CCM()` (`src/posture/__init__.py`) always passes
`record_limit` through to the constructor. Any collector that overrides `__init__`
(to set up a base URL, region, cache, etc.) MUST repeat both parameters and forward
`record_limit` to `super().__init__()`:

```python
def __init__(
    self, config: dict[str, Any] | None = None, *, record_limit: int | None = None
) -> None:
    super().__init__(config, record_limit=record_limit)
    ...
```

Omitting `record_limit` from the override's signature doesn't silently no-op it.
`CCM()` calls every collector with `record_limit` as a keyword argument, so a
collector whose `__init__` doesn't accept it fails with `TypeError: unexpected
keyword argument 'record_limit'` the moment it's constructed. This has bitten every
collector in the codebase at once before (each one independently overrides
`__init__`, so the base class can't enforce it). When adding a new collector, copy
the signature above rather than the older `def __init__(self, config: dict[str, Any]
| None = None) -> None:` shape still visible in some diffs/history.

## Observability

- **Exceptions** (`exceptions.py`): `AuthenticationError`, `RateLimitExhausted`,
  `ResourceUnknown`, `IncompleteCollection`. Each carries structured attributes
  (`source`, `resource`, `hint`, `records_so_far` where relevant). Wrapper scripts
  compose alerts from fields, never by parsing message strings. The library NEVER
  sends alerts (no Slack/webhook/email code, ever). It provides the alerting surface.
  All exceptions propagate; never swallow and continue.
- **Logging:** stdlib `logging`, logger per module (`posture.crowdstrike`), the library
  installs a `NullHandler` and never configures handlers. Consistent fields: source,
  resource, pages, records, retry events, elapsed. **Secrets never appear at any log
  level including DEBUG, enforced by test_redaction.py.**
- **Collection report:** `ccm.report(resource)` returns records fetched, pages, retries,
  429s honoured, NaT/coercion-warning counts, duration, collected_at. Every df also
  carries a `_collected_at` tz-aware UTC column.
- **Rate limiting:** reactive 429 + `Retry-After` at request level, plus proactive
  pacing off `X-RateLimit-Remaining` headers. Exponential backoff when no `Retry-After`
  is given, capped at 60s per attempt.
- **Transient 5xx:** opt-in per collector. A collector that has observed a vendor
  returning 5xx under load raises `TransientServerErrorSignal(status_code,
  retry_after=...)` from `posture.base`; `_request_with_retry` retries it up to 10
  times with the same backoff/jitter/60s cap as 429s, logs each retry, and counts it
  in the report's `retries`. When exhausted, it propagates as `IncompleteCollection` with the
  status code in the message. Raise it only for genuinely transient codes (500/502/
  503/504), never 501/505. Currently used by `crowdstrike.py` only (Spotlight
  vulnerabilities 500s mid-pagination, issue #26). Any other collector hitting the
  same failure mode should adopt the signal in its own status-code check rather than
  adding a bespoke retry loop. Collectors that don't raise it still fail fast on 5xx
  via `raise_for_status()`.
- **Egress hosts are recorded, not declared** (`_egress.py`, `posturecollect
  --record-hosts`, issue #28). Operators behind egress filtering (Snowflake network
  rules, proxies) need every `host:port` up front, but hosts come from operator config
  and vendor responses (regional hosts, redirects, `next` links), so no per-collector
  declaration can be complete and none is kept: it would be a new `catalog()` field and
  a new collector-author duty to backfill and keep honest. Instead the CLI wraps
  `socket.getaddrinfo` for one run and prints the unique `host:port` pairs. Only host and
  port are kept, never URLs, so no path, query string or token can end up in the list.

## Guardrails

- **Anti-overfitting:** anything vendor-specific stays in that vendor's
  `collectors/<vendor>.py` even when it feels general. Promote to `base.py` only when a
  second collector demonstrably needs it. Mark candidates:
  `# CANDIDATE: promote if <vendor> needs this`.
- **Crowdstrike cloud region auto-discovery:** never hardcode a tenant's region.
  Always authenticate against `api.crowdstrike.com/oauth2/token` first; read the
  `X-Cs-Region` header on that response and route every subsequent call to the
  matching regional base URL (`us-1`/`us-2`/`eu-1`/`us-gov-1`). Mirrors FalconPy's
  behaviour. A hardcoded `us-1` base URL will silently 401 on non-us-1 tenants even
  though auth itself succeeds. This bit us once already.
- **Dependencies:** core = `requests` + `pandas` + `python-dotenv` only. No new
  dependencies without explicit approval. Future vendor SDKs and storage backends ship
  as optional extras. `.env` loading is part and parcel of the library, not optional:
  `posture` calls `load_dotenv()` unconditionally at import time. It never overrides
  variables already set in the environment.
- **Out of scope for v1 (do not build):** TTLs or cache configuration, incremental
  sync, alert delivery, per-collector pip packages, unified filter languages.
  (`collect_page()` (see locked decision #3) shipped; it's the deferred `stream()`
  mentioned in earlier versions of this doc. The bundled storage backends shipped in
  1.0.0 and are part of the frozen public surface. See CLAUDE.md's "1.0.0 contract"
  and locked decision #11.)
- Production-ready code only. No placeholder code, no speculative syntax, no TODO-stubs
  that would break at runtime.
- Python 3.10+. Type hints throughout. pytest. Keep it simple: this library is five
  files on purpose, and every rejected feature is a file that doesn't exist.
