# Collector implementation notes

Reference for contributors: per-source rationale and mechanics, covering why something is built the way it is. For configuration and usage, see the [collector pages](collectors/index.md).

## Crowdstrike

Cloud-region auto-discovery is covered under [Guardrails](ARCHITECTURE.md#guardrails) in the architecture notes.
`host_groups` hits the combined endpoint (`/devices/combined/host-groups/v1`)
directly. Group entities come back in one paginated call, offset/limit like
`_query_device_ids`, with no separate query-then-entities round trip (unlike
`hosts` and `zero_trust_assessment`, which query device ids first and batch-fetch
entities against them).

## Crowdstrike CSPM

Falcon Cloud Security (Horizon) is a distinct product
surface from Falcon endpoint protection with its own OAuth2 client/scopes,
hence a separate collector (`env_prefix = "CROWDSTRIKE_CSPM"`) rather than
extending `crowdstrike.py`. Auth and cloud-region discovery (`X-Cs-Region`)
mirror `crowdstrike.py` exactly. They are flagged as a `# CANDIDATE` for promotion
to `base.py` rather than promoted now, per the anti-overfitting rule in
[Guardrails](ARCHITECTURE.md#guardrails).
`iom` and `cloud_asset_inventory` follow the same
query-ids-then-fetch-entities shape as Falcon's `hosts`/`zero_trust_assessment`
(both entities endpoints cap at 100 ids per request, unlike Falcon's,
so their query-page size is capped to match via `_ENTITIES_PAGE_LIMIT`). The
originally planned `ioa` resource was dropped and replaced with
`cloud_risks`: CrowdStrike deprecated the standalone cloud
`/detects/*/ioa/*` endpoints, and the current API reference has no
confirmed direct successor for per-detection cloud IOA data.
`cloud_risks` (`/cloud-security-risks/combined/cloud-risks/v1`, a single
paginated combined-entities call, no separate query step) is the closest
current equivalent, covering both misconfiguration and attack-path risk
findings. Verified during initial live testing: the OAuth2 token endpoint
returns `201 Created` on success, not `200`. The auth status check in
both `crowdstrike.py` and `crowdstrike_cspm.py` accounts for this.
**Caveat:** `MANIFEST` column paths were built from CrowdStrike's public
Falcon Cloud Security API reference, not a live schema introspection.
This is the same caveat as `wiz.py`, `appomni.py`, `snyk.py`, `cloudflare.py`,
`dnsimple.py`, `phriendly_phishing.py`, and `vanta.py`. Verify field
names/nesting against a real tenant's response before relying on this
collector.

## Jamf

Only the fields the accelerator explicitly renamed are ported for
`computers_inventory`, `computers_inventory_detail`, and `mobile_devices`. The
reference implementation passes the rest of each response through via generic
flattening, which posture's allowlist-only manifest doesn't support.
`computers_inventory_detail` fetches one computer at a time by id (from
`computers_inventory`), the same pattern as Okta's `device_users`.

## Intune / MDE / Azure Entra

All three authenticate via Azure AD
client-credentials against the tenant's OAuth2 endpoint through a shared internal
helper, not vendor SDKs. None support incremental sync (the reference
implementations do, via `$filter` checkpoints), so every `collect()` is a full
snapshot, per the [snapshot-semantics decision](ARCHITECTURE.md#locked-design-decisions-do-not-relitigate) (decision 6). `intune`'s
`device_configurations` / `device_configuration_detail` only carry the fields the
accelerator explicitly named as aliases, not the full raw Graph payload it also
flattens generically. `mde`'s `machine_vulnerabilities` uses MDE's bulk export
endpoint (`/api/machines/SoftwareVulnerabilitiesByMachine`, `@odata.nextLink`
pagination) rather than a per-machine fan-out, so one call returns every device's
vulnerabilities. `intune`'s `attack_simulation_users` fetches the targeted-user
report for each `attack_simulations` id (one paginated call per simulation,
click/report/training events kept as JSON blobs rather than exploded into further
tables). `intune`'s `detected_app_devices` uses the same per-parent paginated
fan-out over `detected_apps` ids (shared `_CHILD_LIST_RESOURCES` table), giving the
app-to-device mapping for installed software. Graph returns a trimmed device there
(id and name), so join to `managed_devices` on `device_id` for the rest.

## Dependency-Track

This is self-hosted OWASP Dependency-Track, using raw `requests`
against `<endpoint>/api/v1` with a team API key (`X-Api-Key`). Pagination is
`offset`/`limit` (matching the validated in-house script, Citadel todo 421). A page that
is not exactly full ends the drain, because older servers ignore paging on
`/finding/project/{uuid}` and would otherwise return every row again for page 2.
This is a deliberately small first cut of key tables (the full data set can be huge):
`projects`, plus per-project fan-outs `project_components` (which component
version is in which project) and `project_findings` (which include suppressed
findings by default, so the analysis decision stays visible; pass
`suppressed="false"` to drop them). Policy violations, services, dependency
graphs and the vulnerability catalogue are not collected yet. Column paths
come from the public 4.x OpenAPI spec, not a live server.

## JFrog

One platform URL and one Bearer access token (`JFROG_ENDPOINT`,
`JFROG_TOKEN`) cover Artifactory, Xray, Access and Catalog. Table names are
`jfrog_{service}_{resource}`. The manifest lives in `_jfrog_manifest.py`, transport in
`jfrog.py`. Every endpoint pages differently, all verified live: Xray violations
use a **page number** in `pagination.offset` (1-based, `limit` up to 1000,
ordered by `created`), artifacts use AQL `sort`/`offset`/`limit` (slow on a large
instance: cap with `record_limit` or the `repos` kwarg), Catalog uses GraphQL relay
cursors (the `after` argument is typed `Cursor`, not `String`), and the repository,
user, group and permission tables are a list call plus one detail call per item.
Repository `config` is the full detail document with secret-looking keys redacted.
Catalog's schema is not introspectable, so only fields confirmed to exist are
exposed (`catalog_packages`, `catalog_labels`). The development tenant's Catalog
was empty, and it had no Xray ignore rules, so those two tables are verified for
query shape only. A service the tenant lacks fails only its own tables.
Not collected: Xray builds and scanned artifacts (per-artifact calls), Curation,
Lifecycle, Pipelines and Distribution.

## Aikido

Aikido uses OAuth2 client credentials (Basic auth to `/api/oauth/token`, one-hour
bearer token) against the regional public API: `AIKIDO_CLIENT_ID`,
`AIKIDO_SECRET_KEY` and an optional `AIKIDO_REGION` (`eu` default, `us`, `au`,
`me`; a workspace lives in one). The manifest lives in `_aikido_manifest.py`,
transport in `aikido.py`. Pages are `page` (from 0) plus `per_page`, but the
caps differ per endpoint and the docs are not reliable on them: virtual
machines reject anything above 20 (found live), the issue export allows 5000
(1000 used). Only `open-issue-groups` returns `X-Has-Next-Page` (its pages can
be short once filtered), the rest end on the first short page, and `users` is
one unpaginated call. The rate limit is 20 calls a minute per workspace, so
big pages matter. Aikido reports "never scanned" as `-1` in `last_scanned_at`;
`_fetch_page` turns that into null. `issues` is the full export of every status
(override with `filter_status`), `issue_groups` is the open feed only. Derived
tables: `issue_group_locations`, `code_repo_labels`, `container_labels`,
`team_responsibilities`. Verified live on the `eu` region only, on a workspace
with no clouds, containers, teams or virtual machines, so those four tables'
columns come from the API reference alone, as does the token host of the other
regions. Not collected: compliance overviews, pentests, SBOM and licence
exports, Zen, endpoint protection, autofix and every write endpoint.

## UpGuard

`vendor_risks` fans a single request out per vendor across a thread pool
(1 to 60s per vendor, and there can be hundreds). The request is unpaginated,
because UpGuard's `/risks/vendors` has no pagination. `_fetch_risks_for_hostname` returns
a `(records, truncated)` tuple rather than a bare record, so this fan-out
hand-rolls the resumable-progress pattern directly against
`self._fanout_progress["vendor_risks"]` instead of calling
`Collector._resumable_fanout`. See [Performance: per-item fan-out](ARCHITECTURE.md#performance-per-item-fan-out)
for why, and for the reference shape.

## KnowBe4

`pst_recipients` (per-recipient phishing test results) fans out one
paginated call per PST id across a bounded thread pool via
`Collector._resumable_fanout`, the same per-item fan-out pattern as UpGuard's
`vendor_risks`. PST ids are read from `psts` internally unless a `pst_ids` kwarg
is given.

## Salesforce

Auth is the OAuth2 client credentials flow (consumer key and secret against the
org's My Domain host); SOAP username/password login was removed in 2.0.0.
`simple_salesforce` remains an approved vendor-SDK
exception alongside `pytenable` (see the dependencies rule in [Guardrails](ARCHITECTURE.md#guardrails)). Resources
aren't hand-written per endpoint: `salesforce.json` declares one entry per
Salesforce object as a flat `{field_name: type}` map, and both the SOQL query
and the manifest are generated from that file.

## Tenable.io

`pytenable`'s export jobs are bespoke server-side machinery
(polling, chunking) that the base class's generic REST pagination scaffold can't
express, so this is the other approved vendor-SDK exception.

## Tenable.sc

This collector also uses `pytenable`, for the same reason as Tenable.io
(`sc.analysis.vulns` is a job-backed export generator). Unlike Tenable.io,
Tenable.sc is self-hosted with no shared cloud host, so `endpoint` is
required config. `hosts` and `asset_ips` go through pytenable's raw
`sc.get(...)` passthrough rather than a dedicated SDK accessor, because pyTenable
has none for these two endpoints. They were ported from an existing in-house
extraction script. Both are scoped to a single named Tenable.sc asset list
(default `"Non Crowdstrike Assets"`, since Crowdstrike-covered hosts are
already collected via `crowdstrike.py`) via an `asset_name` kwarg, resolved
to the list's asset id through one `asset` lookup cached per name on the
instance. `asset_ips` is not `derived_from` `assets`: Tenable.sc returns a
list's member IPs as a blob of newline-separated IP addresses/ranges
(`viewableIPs[].ipList`) from a separate per-asset-id endpoint, not a
nested list of objects on the asset list response. Expanding that blob
into one row per IP happens in `_fetch_page` as a fetch-time transform of
raw text, the same shape as `qualys/fo_api.py` converting XML into dicts before
parse.py ever sees the data.
**Caveat:** `MANIFEST` column paths in `tenablesc.py` were built from the
reference extraction script and Tenable.sc's public API reference, not a
live schema introspection against a real instance. This is the same caveat as
`wiz.py`, `appomni.py`, `snyk.py`, `cloudflare.py`, `dnsimple.py`,
`phriendly_phishing.py`, and `vanta.py`. Verify field names/nesting
against a real instance's response before relying on this collector.

## Qualys

The `qualys` source covers the whole subscription: one set of
`QUALYS_*` credentials, a table per dataset across VMDR, Policy Compliance,
TotalAppSec, Global AssetView / CSAM and Container Security. This was decided in 1.14.0, replacing the
separate `qualys_compliance`, `qualys_tas` and `qualys_gav` sources:
Qualys's modules sit on three API families, but that is an implementation
detail, not something a user should have to configure three times. The
`collectors/qualys/` package has one module per family plus one per
module's tables, and `collector.py` only routes each table to its module:
- `fo_api.py`: the `/api/N.0/fo/` XML API on the API server (`base_url`),
  Basic auth, shared by `vm.py` and `compliance.py`. Responses are
  converted into plain dicts at fetch time (streamed with `iterparse`), so
  `parse.py` never has to know XML exists, and pagination follows the full
  next-page URL Qualys returns in a truncated response rather than a token.
  Fatal 409 codes and 401/403 account errors fail at once rather than
  retrying into Qualys's failed-login lockout; the per-window call budget
  is paced proactively from `X-RateLimit-*` headers.
- `vm.py`: `vm_hosts`, `vm_knowledgebase` (the QID catalogue: severity,
  CVSS, CVE; not a per-host finding) and `vm_detections`, one row per
  (host, QID), derived from the per-host detection list (fetched internally
  as `host_detections`). Hosts are requested with `show_asset_id` and
  `show_trurisk` and detections with `show_qds`, keeping only the scores:
  the XML-to-dict conversion drops attributes such as QDS's severity band.
- `gateway.py`: the gateway host's JWT login, shared by `assets.py` and
  `containers.py`.
- `compliance.py`, `webapps.py`, `assets.py`, `containers.py`: see their
  entries under [Qualys Policy Compliance tables](#qualys-policy-compliance-tables), [Qualys TotalAppSec tables](#qualys-totalappsec-tables), [Qualys Global AssetView / CSAM tables](#qualys-global-assetview-csam-tables) and [Qualys Container
  Security tables](#qualys-container-security-tables) later on this page.

Every family authenticates its own requests (Basic auth passed per
request, the gateway JWT fetched lazily on the first gateway request), so a
module the subscription doesn't licence fails only its own tables. The
exception is a rejection of the user itself (`CredentialsRejected` in
`errors.py`: a 401, or an inactive, unregistered or SecureID account):
every family logs in as the same user, so after the first one the
collector sends no further requests in that run and fails each later
table at once. Otherwise one bad password would cost a failed login per
table, each counting towards Qualys's lockout. Column
names are aligned across tables: ids are `str` (`host_id`, `qid`,
`webapp_id`, `asset_id`, ...), and dates follow one vocabulary
(`first_found`/`last_found`/`last_tested`/`last_updated`, `created`,
`last_modified`).

## Wiz

Wiz uses raw `requests` against its single GraphQL endpoint (`.../graphql`,
tenant/region-specific). No cross-tenant discovery mechanism exists, unlike
Crowdstrike's `X-Cs-Region` header, so `api_endpoint` is required config.
Auth is OAuth2 client-credentials (`grant_type=client_credentials`,
`audience=wiz-api`) against a token URL that defaults to Wiz's shared Auth0
endpoint but is overridable via `token_url`, since some tenants are
provisioned on Cognito with a different URL. All three resources
(`cloud_security_issues`, `inventory`, `vulnerabilities`) use direct
cursor-paginated GraphQL queries (`first`/`after`, `pageInfo.hasNextPage`/
`endCursor`) rather than Wiz's async report-export flow. This is a deliberate
choice over the Tenable.io-style export-job pattern, accepting the tradeoff
that very large tenants may need a future report-based path if direct
pagination proves too slow or rate-limited in practice.
**Caveat:** the GraphQL query field paths in `wiz.py`'s `MANIFEST` were built
from third-party connector documentation, not a live schema introspection.
Wiz's own docs were unreachable at the time this collector was written.
Verify field names/nesting against a real tenant's response before relying
on this collector, and correct `MANIFEST` if they don't match.

## ServiceNow

This collector uses raw `requests` against the Table API
(`/api/now/table/{table}`), with no vendor SDK. Resources aren't hand-written
per endpoint: `servicenow.json` declares one entry per table as a flat
`{field_name: type}` map, the same pattern as `salesforce.json` (schema
drives `sysparm_fields` instead of a SOQL query), including the
`schema_file`/`SERVICENOW_SCHEMA_FILE` override. It supports two auth modes
chosen by `auth_type` (config key or `SERVICENOW_AUTH_TYPE`, default
`"oauth2"`): OAuth2 resource-owner password grant against
`/oauth_token.do` (`client_id`/`client_secret`/`username`/`password`) or
HTTP basic auth directly against the REST API user
(`username`/`password`). Base's flat `required_config_keys` can't express
"one of these two credential sets", so `servicenow.py` overrides
`_resolve_config` entirely rather than extending the base class. This is kept
local per the anti-overfitting rule since no other collector needs this
shape yet. `required_config_keys` itself only declares `instance`, so
`catalog()`'s required-config listing doesn't surface the credential keys
for either auth mode. Pagination is offset/limit
(`sysparm_offset`/`sysparm_limit`), the same shape as `sailpoint.py`.
Query filtering (ServiceNow's encoded-query syntax) is a `sysparm_query`
kwarg at `collect()` time, never a manifest default.
**Caveat:** `servicenow.json`'s table/field selection was built from
ServiceNow's public Table API documentation, not a live schema
introspection against a real instance. This is the same caveat as `wiz.py` and
`appomni.py`. Verify field names against a real instance's response
before relying on this collector.

## SailPoint

This collector targets Identity Security Cloud (ISC, the cloud SaaS product
formerly IdentityNow), not IdentityIQ (self-hosted, a different API entirely).
It uses raw `requests` against REST API v3, which is generic OAuth2 client-credentials REST,
so no vendor SDK is needed. Unlike Wiz, the OAuth token endpoint lives on the same
host as the API (`<base_url>/oauth/token`), so no separate `token_url`
config exists. Pagination is offset/limit (`_fetch_page` advances
`offset + limit` each page), not cursor-based like Okta's Link header or
Wiz's GraphQL cursor. Pagination ends when a page returns fewer than
`limit` records. `identities`, `accounts`, `access_profiles`, and `roles`
only carry the fields named in `MANIFEST`. Nested entitlement lists on
`access_profiles`/`roles` are out of scope for this initial cut (no derived
resource declared for them).

## AppOmni

Auth is a static bearer token issued out-of-band in the
AppOmni console (no OAuth flow), the same static-header shape as
UpGuard's `api_key`. Base URL is tenant-specific
(`https://<instance>.appomni.com`, `instance` required config, no
cross-tenant discovery). Pagination is DRF-style: each page's `next` is
already a complete, pre-parameterised URL, so the cursor threaded through
`_fetch_page` is that URL rather than an offset/limit pair. Once the
first page is fetched, subsequent requests `GET` the given `next`
URL directly. `monitored_services` is the one resource with no
pagination envelope at all (a bare JSON list). `policies` and
`posture_policies` hit the same `/policy/` endpoint with different
default query filters (reference policies vs. monitored-service-config
policies). They are two separate resources, not `derived_from`, since each needs
its own network call with its own filter.
**Caveat:** `MANIFEST` column paths in `appomni.py` were built from
AppOmni's public API reference and a prior in-house extraction script,
not a live schema introspection against a real tenant. This is the same caveat as
`wiz.py`. Verify field names/nesting against a real tenant's response
before relying on this collector.

## Snyk

This collector uses raw `requests` against REST API v3 (JSON:API envelope) plus one
v1 endpoint that has no REST equivalent (`members`, org members, a bare
unpaginated list). Auth is a static token (`Authorization: token <TOKEN>`),
the same static-header shape as AppOmni/UpGuard. `organizations` is
the only real top-level paginated resource. REST v3's `links.next` is
already a complete relative path, mirroring `appomni.py`'s DRF `next` URL
but relative rather than absolute. Snyk has no "all orgs" endpoint for
members/projects/issues/targets, so each fans out one call (`members`) or
one paginated loop (`projects`/`issues`/`targets`) per org id across a
thread pool.
This is the same per-item fan-out shape as `knowbe4.py`'s `pst_recipients` (fan
out, then paginate internally per item), not `derived_from`, since each
org's members/projects/issues/targets are their own network call rather
than data nested in the org list response. `_org_id` is injected
client-side into every member/project/issue/target record. `targets`
represents the underlying repo (GitHub/GitLab/etc.) a project scans:
`display_name`, `url`, `is_private`, and the source integration type. It
has no `tags` field of its own. Repo-level tags live on `projects`
(`attributes.tags`, a `{key, value}` array); `projects.target_id`
(`relationships.target.data.id`) is the join key back to `targets.id`.
**Caveat:** `MANIFEST` column paths in `snyk.py` were built from Snyk's
public API reference and a prior in-house extraction script, not a live
schema introspection against a real tenant. This is the same caveat as `wiz.py` and
`appomni.py`. Verify field names/nesting against a real tenant's response
before relying on this collector.

## Cloudflare

This collector uses raw `requests` against REST API v4, with static API token auth
(`Authorization: Bearer ...`), the same static-header shape as
AppOmni/Snyk. Base URL is global (`https://api.cloudflare.com/client/v4`),
with no tenant subdomain or cross-tenant discovery, since the token itself is
scoped to whatever zones it was issued against. `zones` is the only real
top-level paginated resource (`page`/`per_page` with a `result_info`
envelope). Cloudflare has no "all zones' records" endpoint, so
`dns_records` and `cdn_protected_domains` each fan out one paginated call
per zone id across a thread pool. This is the same per-item
fan-out shape as `snyk.py`'s `projects`/`issues` (`requires: "zones"`, not `derived_from`,
since each zone's records are their own network call). `dns_records` and
`cdn_protected_domains` hit the same `/zones/{zone_id}/dns_records`
endpoint with different default filters. `cdn_protected_domains` passes
`proxied=true` server-side to return only the records actually routed
through Cloudflare's CDN, mirroring `appomni.py`'s
`policies`/`posture_policies` pair.
**Caveat:** `MANIFEST` column paths in `cloudflare.py` were built from
Cloudflare's public API reference, not a live schema introspection
against a real tenant. This is the same caveat as `wiz.py`, `appomni.py`, and
`snyk.py`. Verify field names/nesting against a real tenant's response
before relying on this collector.

## DNSimple

This collector uses raw `requests` against REST API v2, with static bearer token
auth (`Authorization: Bearer <token>`), the same static-header shape
as AppOmni/Snyk/Cloudflare. Every v2 endpoint is scoped under an account
id that isn't known up front, so `_authenticate` calls `whoami` once to
discover it and caches it on the instance for every subsequent request.
This is the same "discover, then route" shape as Crowdstrike's cloud-region
lookup, with an account id instead of a base URL. Base URL defaults to
DNSimple's production endpoint but is overridable via `endpoint` config
(DNSimple also runs a sandbox environment at a different host).
`domains` is page/per_page with a `pagination` envelope (`total_pages`),
the same shape as `cloudflare.py`'s `zones`. `zone_records` has no
"all zones' records" endpoint, so it fans out one paginated
`GET /{account}/zones/{zone}/records` call per zone across a thread pool
(`requires="domains"`, zone name = domain name), the same per-item
fan-out shape as `cloudflare.py`'s `dns_records`. A domain with no hosted
zone 404s and contributes no rows, and `_zone` is injected client-side.
The reference implementation this collector was ported from also did
live DNS resolution (MX/TXT/DMARC/DKIM lookups against a hardcoded public
resolver) per domain. That was deliberately left out here since it
requires a new dependency (`dnspython`) outside posture's approved
dependency list and isn't a DNSimple API response at all. Revisit only
with explicit approval to add the dependency.
**Caveat:** `MANIFEST` column paths in `dnsimple.py` were built from
DNSimple's public API reference, not a live schema introspection against
a real account. This is the same caveat as `wiz.py`, `appomni.py`, `snyk.py`, and
`cloudflare.py`. Verify field names/nesting against a real account's
response before relying on this collector.

## PhriendlyPhishing

This collector uses raw `requests` against REST API v0.1, with OAuth2
client-credentials auth, but against a dedicated auth host
(`auth.api.phriendlyphishing.com`) separate from the API host
(`api.phriendlyphishing.com`). This is the same "auth host differs from API
host" shape as Wiz, without Wiz's regional discovery, since
PhriendlyPhishing has one fixed pair of hosts. Pagination is a plain
`page`/`page_size` scheme, the same shape as `knowbe4.py`'s list
resources. `clicks` also takes a server-side `start_time`/`end_time`
date range. The collector defaults it to the trailing 366 days (plus
one day forward, mirroring the reference extraction script this
collector was ported from) but kwargs win over that default per the
kwargs-override-defaults rule (locked decision 4 in the [architecture notes](ARCHITECTURE.md#locked-design-decisions-do-not-relitigate)).
**Caveat:** `MANIFEST` column paths in `phriendly_phishing.py` were
built from the reference extraction script, not a live schema
introspection against a real tenant. This is the same caveat as `wiz.py`,
`appomni.py`, `snyk.py`, `cloudflare.py`, and `dnsimple.py`. Verify
field names/nesting against a real tenant's response before relying on
this collector.

## Vanta

This collector uses raw `requests` against REST API v1, with OAuth2 client-credentials
auth against a fixed global host (`https://api.vanta.com/oauth/token`,
scope `vanta-api.all:read vanta-api.all:write`). It is the same
client-credentials shape as `wiz.py`, but with no regional/tenant
discovery or `token_url` override, since Vanta has one shared API host
for every tenant. Every resource (`controls`, `documents`, `frameworks`,
`groups`, `integrations`, `monitored_computers`, `people`, `tests`,
`vulnerabilities`, `vulnerable_assets`, `vulnerability_remediations`) is
its own top-level paginated endpoint, with no fan-out and no `derived_from`.
Pagination is cursor-based (`pageSize`/`pageCursor` query params) with a
`results.data` / `results.pageInfo.hasNextPage` / `results.pageInfo.endCursor`
envelope, ported from an existing in-house extraction script.
**Caveat:** `MANIFEST` column paths in `vanta.py` were built from Vanta's
public API reference and that extraction script, not a live schema
introspection against a real tenant. This is the same caveat as `wiz.py`,
`appomni.py`, `snyk.py`, `cloudflare.py`, `dnsimple.py`, and
`phriendly_phishing.py`. Verify field names/nesting against a real
tenant's response before relying on this collector.

## Crowdstrike Identity Protection (IDP)

Falcon Identity Protection
(formerly Preempt) is a distinct product surface from Falcon endpoint
protection and Falcon Cloud Security, hence a separate collector
(`env_prefix = "CROWDSTRIKE_IDENTITY"`) rather than extending
`crowdstrike.py`. Auth and cloud-region discovery (`X-Cs-Region`) mirror
`crowdstrike.py`/`crowdstrike_cspm.py` exactly. They are flagged as a
`# CANDIDATE` for promotion to `base.py` rather than promoted now, per
the anti-overfitting rule. `entities` (identity inventory/risk) is the
one resource with no REST query-then-entities pair. CrowdStrike exposes
Identity Protection's inventory only through a GraphQL endpoint
(`/identity-protection/combined/graphql/v1`, cursor-paginated via
`pageInfo.hasNextPage`/`endCursor`), the same GraphQL shape as `wiz.py`.
`entity_risk_factors` explodes the nested `riskFactors` list into its own
grain (`derived_from` `entities`), the same pattern as
`vulnerability_remediations` off `vulnerabilities`. `detections`
(identity-related alerts) instead uses the shared Falcon Alerts API v2
(`/alerts/queries/alerts/v2` + `/alerts/entities/alerts/v2`, filtered to
`product:'idp'` by default), the same query-ids-then-fetch-entities shape
as `crowdstrike.py`'s `hosts`, batching `composite_ids` instead of
device ids.
**Caveat:** `MANIFEST` column paths and the GraphQL query in
`crowdstrike_identity.py` were built from CrowdStrike's public API
reference and third-party connector documentation, not a live schema
introspection against a real tenant. This is the same caveat as `wiz.py`,
`appomni.py`, `snyk.py`, `cloudflare.py`, `dnsimple.py`,
`phriendly_phishing.py`, and `vanta.py`. Verify field names/nesting
against a real tenant's response before relying on this collector.

## Whistic

This collector uses raw `requests` against Whistic's Public API
(`https://public.whistic.com/api`), with static token auth via the `api-key`
header, the same static-header shape as AppOmni/Snyk/UpGuard.
`endpoint` is optional config (not in `required_config_keys`, since it has
a default), normalised manually in `__init__` the same way `dnsimple.py`
handles its optional `endpoint` override. `vendors` (the catalogue list)
and `vendor_details` (one `GET /vendors/{identifier}` fan-out per id,
same per-item fan-out shape as `appomni.py`'s `policy_risk_summary`) are
the only two resources. Whistic's write endpoints (vendor
create/update, vendor intake form submission) are out of scope, since
posture is a read-only collection library.
**Caveat (pagination inferred, not confirmed):** `GET /vendors` returns
a bare JSON array with no envelope, `next` link, or total count.
Whistic's own Python SDK (a separate project this collector was analysed
against, not vendored) assumes an older `_embedded`/`_links.next.href`
HATEOAS shape that the current public OpenAPI spec no
longer documents. The spec was fetched live from
`/docs/api-docs`, and the SDK itself predates or doesn't match it. The current spec's `cursor` query param is described
only as "begin with the vendor after the specified one," with no field
named as the cursor source. `_fetch_page` assumes the last returned
vendor's own `identifier` is a valid cursor value and stops once a page
comes back shorter than `page_size`. This is the same short-page heuristic
`knowbe4.py` used pre-cursor-migration. **Verify this actually
terminates against a live tenant before relying on this collector.** It is
the same caveat tier as `wiz.py`/`appomni.py`/etc., but stronger, since the
pagination mechanism itself (not just field names) is unverified.
`MANIFEST` column paths for both resources come from the OpenAPI spec's
`VendorPreview`/`Vendor` schemas, not a live tenant response.

## Cortex Cloud

This collector covers Palo Alto's Cortex Cloud, using raw `requests` against Cortex Cloud's
Public API (`https://api-<fqdn>/public_api/v1/...`), with no vendor SDK.
It shares its API platform with Cortex XDR/XSIAM, hence the `x-xdr-*`
header names. Auth is a static API key plus a separate numeric API Key ID
(`token`/`api_key_id` config, `Authorization`/`x-xdr-auth-id` headers,
"Standard" key mode). Cortex also documents an "Advanced" mode with a
per-request nonce/timestamp/sha256 hash, not implemented here since
Standard is what was verified against a live tenant. `endpoint` is
required config (the tenant's `api-<fqdn>` host), with the same
no-cross-tenant-discovery shape as `wiz.py`'s `api_endpoint`.
**Live-verified against a real tenant** (2026-08-19), including two
corrections to Cortex's own published docs: `assets`
(`POST /public_api/v1/assets`) caps at page size 1000, not the
documented 5000 (confirmed via a 400 at 1001); `issues`
(`POST /public_api/v1/issue/search`) caps at 100. The two endpoints'
response envelopes also use inconsistent key casing (`reply.data[]`/
`reply.metadata.total_count` for `assets` vs. `reply.DATA[]`/
`reply.TOTAL_COUNT` for `issues`). Both are handled explicitly in
`_fetch_page` rather than assumed identical.
Every record on both endpoints comes back with **literal flat keys
containing dots** (`{"xdm.asset.name": "..."}` is one key, not a nested
object) rather than genuinely nested JSON. `_nest_dotted_keys` reshapes
each record into a real nested dict at fetch time so `parse.py`'s
dotted-path column lookup works unchanged, the same "transform before
parse.py ever sees it" shape `qualys/fo_api.py`/`tenablesc.py` use for XML.
`assets` is a unified multi-cloud/identity/code/image inventory
spanning dozens of asset types under one `xdm.asset.*` envelope.
`MANIFEST` only declares the core fields present on every type (id,
name, provider, type classification, cloud region/account, observed
timestamps, related-issues/cases rollups). The many type-specific
extension namespaces sampled live (`xdm.identity.*`, `xdm.image.*`,
`xdm.code.*`, `xdm.software_package.*`, and more) are out of scope for
this initial cut. `issues` covers both misconfiguration and
vulnerability-style findings in one feed (Cortex's own terminology).
`vulnerabilities` (one row per CVE/asset pair) comes from Cortex's
separate Vulnerability Management API via its **snapshot** export
(`POST /vulnerability-management/v1/vulnerability-finding/snapshot`, with
no `/public_api` prefix and the body in `request_data`), not the paginated
`.../vulnerability-finding/search`. Search is capped at 1,000 requests
per rolling 24h at a 10,000-row max page size (~10M rows/day) with
expiring page tokens, too little for tenants with tens of millions of
findings. The snapshot returns everything as one NDJSON stream, read in
`_SNAPSHOT_BATCH_SIZE`-line pages via a `_SnapshotStream` cursor (the
open response and its line iterator) so memory stays bounded. Because it
is limited to **10 requests per rolling 24h** and the stream can't be
resumed, it deliberately opts out of the base class's retries: the
snapshot request isn't retried on 429, 401/403 or a connection
error/timeout (any of which may already have consumed quota), and a
mid-stream failure isn't retried at all (see [locked decision 7](ARCHITECTURE.md#locked-design-decisions-do-not-relitigate)). All of these
raise `_SnapshotFailed`, surfaced as `IncompleteCollection`.
`record_limit` is sent as the snapshot's server-side `limit` so a smoke
test doesn't open the full stream. Optional `snapshot_timeout` config
sets the per-read socket timeout (default 600s), since the server runs
an XQL query before the first byte. **`vulnerabilities` is not
live-verified** and was built from the OpenAPI spec only. Open questions: whether
Standard keys are accepted (the spec also lists a nonce scheme), the
stream's record field names, the undocumented body shape of the
"inline JSON" small-result variant (only a bare list or `reply.data` is
accepted; anything else fails loudly), and the server's default
lookback window applied when no `timeframe` kwarg is given. A bare
`collect("vulnerabilities")` may not be the full dataset.

## Kandji

Kandji is an Apple-only MDM (macOS/iOS/iPadOS/tvOS), rebranded to "Iru".
Existing tenant hosts still resolve at
`https://<subdomain>.api.kandji.io` (or `.api.eu.kandji.io` for EU
tenants), so `api_url` is required config (the full tenant host, no
cross-tenant discovery mechanism) rather than a bare subdomain. This is the same
"no discovery, operator supplies the host" shape as `wiz.py`'s
`api_endpoint`. Auth is a static bearer token issued out-of-band in the
Kandji console, the same static-header shape as
AppOmni/Snyk/UpGuard. The collector uses raw `requests`, with no vendor SDK. Two pagination
shapes coexist: `devices` returns a bare JSON list with no envelope at
all (limit/offset, stop on a short page, the same shape as AppOmni's
`monitored_services`); `blueprints` and `vulnerabilities` return a
DRF-style `{"count", "next", "previous", "results"}` envelope where
`next` is already a complete URL. This is the same cursor shape as AppOmni's
`policies`/`open_policy_issues`, despite `vulnerabilities` using
`page`/`size` rather than `limit`/`offset` for its own default params
(irrelevant once `next` takes over). `device_details` (one row per
device), `device_parameters` (one row per device per blueprint
compliance parameter), and `device_library_items` (one row per device
per assigned library item) each fan out one call per id via
`Collector._resumable_fanout` (`GET /devices/{id}/details`,
`/parameters`, `/status` respectively), with `requires: "devices"` so
the id list replays from the session cache instead of re-collecting
`devices` over the network three times (the same per-item fan-out shape
as `intune.py`'s `managed_device_detail`; ids come from a `device_ids`
kwarg if given). `device_parameters`/`device_library_items` inject
`device_id` client-side from the fan-out id and explode the per-device
response list into rows.
`devices`, `device_details`, `device_parameters` and
`device_library_items` column paths are verified against a live tenant's
responses. `device_details` is a deeply section-keyed object
(`general`/`mdm`/`filevault`/`hardware_overview`/`activation_lock`/
`recovery_information`/`security_information`/`kandji_agent`/`network`).
Firewall/Gatekeeper/SIP state is *not* carried there, only as named
compliance rows in `device_parameters` ("Enable Firewall" / "Enable
Gatekeeper" / "Enable System Integrity Protection"), and only when the
tenant's blueprint includes those checks.
**Caveat:** `blueprints` and `vulnerabilities` column paths were built
from Kandji's public API reference, a third-party Python wrapper
(frefrik/python-kandji), and a third-party MCP server built against this
API, not a live schema introspection. This is the same caveat tier as `wiz.py`,
`appomni.py`, `snyk.py`, `cloudflare.py`, `dnsimple.py`,
`phriendly_phishing.py`, `vanta.py`, and `crowdstrike_identity.py`.
`vulnerabilities`' exact grain (a CVE catalogue vs. a per-device detection
feed) is also unconfirmed, though the endpoint path itself was
independently corroborated by two sources. Verify those two resources
against a real tenant's response before relying on them.

## SonarCloud

This collector uses raw `requests` against SonarCloud's hosted Web API
(`https://sonarcloud.io/api`), with no vendor SDK. It targets SonarCloud
(SaaS), not self-hosted SonarQube Server, which is a different API surface,
unverified here. Auth is a static user token
(`Authorization: Bearer <token>`), the same static-header shape as
Snyk/AppOmni/UpGuard. `organization` is required config: almost every
endpoint is scoped to one org key and SonarCloud has no cross-org
discovery, the same no-discovery shape as Wiz's `api_endpoint`.
`organizations` and `projects` are real top-level resources, `p`/`ps`
paginated with a `paging.total` envelope, the same shape `issues` uses.
`hotspots`, `quality_gate_status`, and `measures` are all per-project
(SonarCloud has no org-wide endpoint for any of the three), so each fans
out one call per project key across a thread pool via
`Collector._resumable_fanout`, the same per-item fan-out shape as
`snyk.py`'s `members`/`projects`/`issues` (not `derived_from`, since each
project's data is its own network call). `measures` explodes to one row
per (project, metric) rather than one wide row per project, since grain
is sacred and SonarCloud's response nests a metric list per component.
**Live-verified against a real organisation** (2026-08-24): all six
resources (`organizations`, `projects`, `issues`, `hotspots`,
`quality_gate_status`, `measures`) returned correctly-shaped data,
including the `hotspots` field set, which was the lower-confidence guess
at write time. The [SonarCloud credentials runbook](credentials/sonarcloud.md) documents provisioning a
dedicated read-only organisation member and generating its user token.

## runZero

This collector uses raw `requests` against runZero's Export API
(`https://console.runzero.com/api/v1.0`), with no vendor SDK. Auth is a static
Export API key issued out-of-band in the runZero console. It is export-only by
design, with no write capability regardless of the generating user's own role.
`assets` hits the bulk export endpoint (`/export/org/assets.json`), a
single unpaginated request returning a bare JSON array, the same
"no envelope at all" shape as Kandji's `devices`/AppOmni's
`monitored_services`. `endpoint` is optional config for a self-hosted
console, the same shape as DNSimple's `endpoint`.
**Caveat:** ported from a legacy in-house extraction script (which called
only `/export/org/assets.json`) and cross-checked against runZero's public
Export API documentation. No live credentials were available to verify
this collector against a real org's response. It is the same caveat tier as
`wiz.py`/`appomni.py`/etc., but stronger: verify both field names and the
single-unpaginated-call assumption before relying on this collector.

## Select Star

This collector uses raw `requests` against Select Star's REST API v1
(`https://api.production.selectstar.com`), with no vendor SDK. Auth is a static
token, header shape `Authorization: Token <token>` (Select Star's own
scheme, not `Bearer`). Pagination is DRF-style with `next` already a
complete URL, the same shape as AppOmni's `policies`/`open_policy_issues`.
`databases` and `tables` are the only two resources, the pair the legacy
extraction script this collector was ported from actually called.
**Caveat:** ported from that legacy script and cross-checked against
Select Star's public API documentation. No live credentials were
available to verify this collector against a real workspace's response.
It is the same caveat tier as `wiz.py`/`appomni.py`/etc. Verify field names/nesting
before relying on this collector.

## Obsidian Security

This collector uses raw `requests` against Obsidian's GraphQL API
(`https://api.obsec.io/v1/gql`), with no vendor SDK. Auth is a static bearer
token, the same static-header shape as AppOmni/Snyk/UpGuard, over
GraphQL POST rather than REST GET. Pagination is cursor-based but with
Obsidian's own field names (`has_more_results`/`cursor` on the top-level
query result) rather than `wiz.py`'s Relay-style `pageInfo.hasNextPage`/
`endCursor`. `posture_rules` (`ListGlobalPostureRules`) is the global
posture-rule catalogue; `posture_rule_tenant_states` explodes each rule's
nested `tenant_states` list to its own grain (`derived_from`
`posture_rules`), the same shape as `crowdstrike.py`'s
`vulnerability_remediations`. `posture_scores`
(`getScoreRankWidgetData`) reshapes a `{key: {...metrics}}` dict per
scoring period into one flat record per key at fetch time (the same
"transform before parse.py ever sees it" shape `qualys/fo_api.py`/`tenablesc.py`
use for their own non-record-list envelopes) and folds both groupings
the query returns in one call (by platform, by compliance standard) into
one resource distinguished by a `group_by` column, rather than querying
twice for data already in hand. It defaults to the trailing day
(`interval: DAILY`), and kwargs win over that default per the
kwargs-override-defaults rule (locked decision 4 in the [architecture notes](ARCHITECTURE.md#locked-design-decisions-do-not-relitigate)).
**Caveat:** ported directly from a legacy in-house extraction script, not
a live schema introspection. No live credentials were available to
verify this collector. It is the same caveat tier as `wiz.py`/`appomni.py`/etc., but
stronger for `posture_scores`' pagination: the reference script advances
the cursor using only the platforms grouping's `has_more_results`/
`cursor` and ignores the compliance grouping's own pagination state
entirely. This was carried forward unchanged rather than guessed at, which means
a tenant with more compliance-grouped pages than platform-grouped ones
could see that grouping truncate silently. Verify field names, the
compliance-side pagination assumption, and the score payload's actual
metric keys against a real tenant's response before relying on this
collector.

## Nullify

This collector uses raw `requests` against Nullify's REST API
(`https://api.<TENANT>.nullify.ai`), with no vendor SDK. Auth is a static
service-account token, the same static-header shape as
AppOmni/Snyk/UpGuard. `endpoint` is required config (tenant-scoped host,
no cross-tenant discovery, the same shape as Wiz's `api_endpoint`).
`github_owner_id` is also required config, not a per-call kwarg. It
identifies which tenant's data a request reads (the "who am I" side of
the kwargs-vs-config split, locked decision 5 in the [architecture notes](ARCHITECTURE.md#locked-design-decisions-do-not-relitigate)), appended to every request rather than
exposed for the caller to vary per collect(). Pagination is cursor-based
(`limit`/`nextToken` on the request, `nextToken` echoed back on the
response). The resources are `repositories` (`/admin/repositories`), `sca_events`
(`/sca/events`) and `sast_events` (`/sast/events`).
**This collector replaces a legacy in-house extraction script confirmed
broken against Nullify's current public API** (checked directly against
docs.nullify.ai, 2026-08-25): the legacy script paginated both event
endpoints with a `fromEvent` query param and read the next cursor from a
`nextEventId` response field. Neither exists in Nullify's documented API;
the real pagination contract is `nextToken` on both sides. Against the
real API the legacy script's loop would have silently stopped after one
page every time. The legacy script's fourth resource,
`/sca/counts/severity/latest`, does not appear anywhere in Nullify's
current public API reference (checked the dependency-analysis, SAST, and
admin pages directly) and was dropped rather than kept as a resource that
would 404 against every real tenant.
**Caveat (weaker tier than usual):** endpoint paths, auth, and the
pagination contract are confirmed from Nullify's public docs, but the
docs' response-schema examples are embedded in a rendered component this
collector could not extract as plain text, so `MANIFEST`'s field names
are inferred from each endpoint's documented purpose and comparable
collectors in this codebase (`snyk.py`'s `issues`, `wiz.py`'s
`vulnerabilityFindings`) rather than confirmed against any schema or
example payload. No live tenant was available to verify against. Treat
every column name as a guess and verify against a real tenant's response
before relying on this collector.

## UptimeRobot

This collector uses raw `requests` against API v2
(`https://api.uptimerobot.com/v2/<method>`), with no vendor SDK. Every method
is an HTTP `POST` with a form-encoded body. The API key is an `api_key`
body field, not a header, so `_authenticate` establishes no session
state and a bad key surfaces as `UnauthorizedSignal` from `_post` on the
first call (a `stat: fail` body with HTTP 200, so the status code can't be
trusted). There is one fixed base URL, no tenant host, and no OAuth. A read-only key
(`ur…` prefix) is preferred over a main key (`u…`, read + write) but both
work. `monitors`, `monitor_logs`, and `monitor_response_times` all hit
the single `getMonitors` endpoint with different expansion params.
`monitors` requests `custom_uptime_ratios=1-7-30-90` and
`all_time_uptime_ratio` and splits the dash-joined ratio/`custom_down_durations`
strings into `uptime_ratio_<n>d`/`down_duration_<n>d` columns at fetch
time (the `qualys/fo_api.py`/`cortex_cloud.py` "reshape before parse.py" shape).
`monitor_logs`/`monitor_response_times` explode each monitor's nested
`logs`/`response_times` array into their own grain in `_fetch_page`
rather than via a `derived_from` manifest, since each needs its own
`getMonitors` call with its own params. `monitor_logs` is **time-window
scoped** because the log feed is noisy/unbounded: bare `collect()`
returns the trailing 48 h, overridable with a synthetic
`logs_window_hours` kwarg (popped before the request, never sent) or the
native `logs_start_date`/`logs_end_date` epoch params. The latter lets a
caller build a delta extractor. The two window kwargs are mutually
exclusive (`ValueError`). This is kwarg-driven query scoping, not
stateful incremental sync. No checkpoint is stored; each run is still a
full point-in-time pull of whatever window is asked for. `account`
(`getAccountDetails`, one row) and `alert_contacts` (`getAlertContacts`,
offset/limit on a top-level `total`) are separate simple endpoints.
**Live-verified** against a real account (2026-08-29): all five
resources' envelopes, field names, and the `stat: fail` error shape.

## Healthchecks.io

This collector uses raw `requests` against the Management API v3
(`https://healthchecks.io/api/v3/`), with no vendor SDK. Auth is a static
per-project key in the `X-Api-Key` header. The collector targets the
**read-only** key (`hcr_` prefix), which can list checks and read flips
but not channels or ping detail. `api_url` is optional config
(default `https://healthchecks.io`, normalised) for self-hosted
instances, the DNSimple `endpoint` shape. `checks` is one unpaginated
`GET /checks/` (`{"checks": [...]}`, no envelope pagination), with
optional server-side `slug`/`tag` filters. `flips` (the recorded up/down
history, `up` = 1 recovered / 0 down) is a per-check fan-out via
`Collector._resumable_fanout` (`requires: "checks"`, not `derived_from`,
since each check's flips are their own `GET /checks/<id>/flips/` call), keyed
by `uuid or unique_key` since the flips endpoint accepts either.
`_check_key`/`_check_name` are injected client-side. `flips` is time-window
scoped (default trailing 90 days) via exactly one of `flips_window_hours`
(synthetic, converted to native `seconds`), `seconds`, or `start`/`end` (the
since-instant / delta-extractor form). The native `seconds` param is
capped at 365 days server-side, so a computed lookback above that raises
`ValueError` rather than 400ing mid-fan-out. `start`/`end` (uncapped)
is the path for longer ranges. Both `uuid` and `unique_key` are declared
in `MANIFEST` so the collector also works with a read-write key.
**Live-verified** against a real project with a read-only key
(2026-08-29): `checks`, `flips` (`unique_key` addressing, the window
params, and the 365-day `seconds` cap).

## Miro

This collector uses raw `requests` against REST API v2 (`https://api.miro.com`),
with no vendor SDK. Miro has **no client-credentials grant** (the token
endpoint 401s `Unsupported grant type`), so auth is a static
`authorization_code`-minted access token supplied as `access_token`
config (`MIRO_ACCESS_TOKEN`). The app's `client_id`/`client_secret`
are unused. The org id every `/v2/orgs/{org_id}/...` endpoint needs is
discovered via a one-time `GET /v1/oauth-token` in `_authenticate`
(cached on the instance), the DNSimple/Crowdstrike "discover then route"
shape. There are two pagination shapes: offset/limit with a `total` envelope
(`boards`, `board_members`) and Miro's `cursor`-list (`org_members`,
`teams`, `team_members`, `audit_logs`). Three per-item fan-outs run via
`Collector._resumable_fanout`: `board_members` and `board_classifications`
over boards (`requires: "boards"`; `board_classifications` takes each
board's `team.id` for its path and treats a 404 as "no label", giving an absent
row), and `team_members` over teams (`requires: "teams"`). `boards` flattens
the board object's `policy.sharingPolicy`/`policy.permissionsPolicy`
into `sharing_*`/`perm_*` columns, which are the exposure signal. `audit_logs`
is time-window scoped (the endpoint requires `createdAfter`/
`createdBefore`): default trailing 30 days, overridable with
`window_hours` (synthetic) or `created_after`/`created_before`
(epoch/ISO, mutually exclusive with `window_hours`). A 403
`insufficientPermissions` raises `PermissionDeniedSignal` (fail fast,
message kept) since it means a missing scope or non-Enterprise plan, not
a transient error.
**Partly live-verified** (2026-08-29): `boards` and `board_members`
against a non-Enterprise team. `org_members`, `teams`, `team_members`,
`audit_logs`, `board_classifications` were built from Miro's published
OpenAPI reference only, because the test token lacked the Enterprise scopes.
This is the same caveat tier as `wiz.py`/`appomni.py`. Verify field names/nesting
against a real Enterprise tenant before relying on those five.

## Cisco Duo

This collector uses raw `requests` against the Duo Admin API
(`https://api-XXXXXXXX.duosecurity.com/admin/v1/...`), with no vendor SDK.
Unlike every other collector here there is no token to cache: each
request is individually signed with an HMAC-SHA1 over a canonical string
(RFC-2822 date, method, host, path, sorted+url-encoded query params)
keyed by the integration's secret key, sent as HTTP Basic auth
(integration key = username, hex signature = password). The exact query
string that is signed has to be the exact query string that is sent, so
`_signed_get` builds it once and passes it through verbatim rather than
letting `requests` re-encode a params dict. `_authenticate` is only a
cheap signed `users?limit=1` probe to fail fast on bad creds. Pagination
is one `offset`/`limit` scheme shared by every list endpoint, envelope
`{"stat": "OK", "response": [...], "metadata": {"next_offset": N}}`.
Duo timestamps are epoch seconds, handled by `parse.py`'s magnitude cascade with
no `format` hint. `api_hostname` is a `url_config_key`.
**Caveat:** `MANIFEST` built from Duo's public Admin API reference, not a
live tenant. This is the same tier as `wiz.py`/`appomni.py`.

## Drata

This collector uses raw `requests` against Drata's Public API
(`https://public-api.drata.com`), with no vendor SDK and a static bearer token.
`endpoint` is optional config (EU tenant at `public-api.eu.drata.com`),
a `url_config_key` with a default set and normalised in an overridden
`_resolve_config` the same way `dnsimple.py` handles its optional
`endpoint`. Every resource is a real top-level `page`/`limit` paginated
endpoint (`{"data": [...], "total": N}`), with no fan-out and no `derived_from`,
the same shape as `vanta.py`.
**Caveat:** `MANIFEST` built from Drata's public API reference, not a
live tenant. This is the same tier as `wiz.py`/`appomni.py`.

## SecurityScorecard

This collector uses raw `requests` against
`https://api.securityscorecard.io`, with no vendor SDK and static token auth with
the `Authorization: Token <token>` scheme (not `Bearer`, same as
`select_star.py`). `portfolios` is the one top-level resource (bare
`{"entries": [...]}`, no pagination). `portfolio_companies`
(`requires: "portfolios"`) fans out one `offset`/`limit` call per
portfolio id; `company_factors` (`requires: "portfolio_companies"`) fans
out one call per company domain. Both run via `Collector._resumable_fanout`,
the same per-item fan-out shape as `cloudflare.py`'s `dns_records`.
`_portfolio_id`/`_domain` are injected client-side; a 404 (no computed
scorecard yet) is treated as a confirmed-empty result for that id.
**Caveat:** `MANIFEST` built from SecurityScorecard's public API
reference, not a live tenant. This is the same tier as `wiz.py`/`appomni.py`.

## Rapid7 InsightVM

This collector uses raw `requests` against the Insight **cloud**
platform's VM v4 integration API
(`https://<region>.api.insight.rapid7.com/vm/v4/integration/...`), not
the on-prem Security Console API v3 (basic auth, different surface).
Auth is a static `X-Api-Key` header, with no token exchange. `region` selects the API
host (a key is region-bound), with an explicit `endpoint`
(`url_config_key`) override; the base URL is built in `__init__`.
`assets` is a `POST` search (empty body = all) paginated by an opaque
`metadata.cursor`; `vulnerabilities` is a `GET` paginated by `page`
number against `metadata.totalPages`. These are two shapes with one
`{"data": [...], "metadata": {...}}` envelope.
**Caveat (stronger than `wiz.py`'s):** the v4 integration API's envelope
and field casing are only partly documented; verify both field
names/nesting *and* that pagination terminates against a real tenant.

## Microsoft Defender for Cloud

This collector uses raw `requests` against Azure Resource
Manager (`https://management.azure.com/subscriptions/{id}/providers/
Microsoft.Security/...`). Auth is Azure AD client-credentials via the
shared `_azure_oauth.py` (`fetch_azure_ad_token` + `graph_get_json`),
against the ARM scope instead of Graph's. `subscription_id` is
required alongside the tenant/client/secret triad, so one instance is one
subscription snapshot. Pagination is ARM's `{"value": [...],
"nextLink": "<url>"}` where `nextLink` is a complete URL fetched verbatim
(its own `api-version` + `$skipToken`), the same "cursor is the next URL"
idea as `appomni.py`. Each resource pins the `api-version` its endpoint
requires (there is no single version covering all of
`Microsoft.Security`). Resources: `secure_scores`,
`secure_score_controls`, `assessments`, `sub_assessments`, `alerts`,
`regulatory_compliance_standards`.
**Caveat:** `MANIFEST` built from the public Azure REST reference, not a
live subscription. This is the same tier as `wiz.py`/`azure_entra.py`.

## GCP Security Command Center

This collector uses raw `requests` against SCC REST v1
(`https://securitycenter.googleapis.com/v1/organizations/{org}/...`).
Auth is a service-account JWT-bearer exchange **without** domain-wide
delegation. The service account acts as itself, and access comes from an
org-level IAM role (`roles/securitycenter.adminViewer`). `_google_oauth.py`
was refactored to factor the JWT signing + token exchange into
`_sign_and_exchange`, with the existing `fetch_google_workspace_token`
(impersonating `sub=admin_email`) and the new
`fetch_google_service_account_token` (`sub` omitted) both delegating to
it. This was promoted per the anti-overfitting rule now that a second Google
collector needs the signing but not the impersonation. `cryptography` is
the same optional dependency as Google Workspace
(`posture[gcp_security_command_center]`). `organization_id` is required
(SCC is org-level). Pagination is Google's `pageSize`/`pageToken`/
`nextPageToken`. `findings`/`assets` wrap each row in a result envelope
(`listFindingsResults[].finding` + sibling `resource`,
`listAssetsResults[].asset`), and the manifest reads straight through via
dotted paths, with no fetch-time reshaping. `assets` uses the legacy asset
inventory endpoint (see [BACKLOG.md](BACKLOG.md) for the v2 resource API
follow-up).
**Caveat:** `MANIFEST` built from the public SCC v1 reference, not a
live org. This is the same tier as `wiz.py`/`appomni.py`.

## HTTP headers

This collector uses raw `requests` against a caller-supplied host list, with no
vendor SDK and no credential. It makes two deliberate deviations from the usual
collector contract (see the posture Citadel room, entries 232/233/234):
* **The host list is the scope boundary.** Every other collector takes a
  credential and gets whatever the vendor's IAM entitles it to. There is
  no gatekeeper here, so `hosts` (config key / `HTTP_HOSTS`,
  comma-separated, or the `hosts` kwarg, which can be a string or a list, with the kwarg winning)
  *is* the authorisation mechanism. It defaults to empty and an empty
  resolved list short-circuits `_fetch_page` before any request ("no
  fake credential, unscoped call is genuinely free"), so a generic loop
  over every source makes zero network calls against this one.
* **Per-host failure handling, not all-or-nothing.** N independent hosts
  in one call; one timing out or refusing must not discard the rest. A
  network failure (and a malformed scope entry, such as a host with no
  `http://`/`https://` scheme, which is mandatory and never defaulted) is
  caught inside `_fetch_page` and emitted as a row with `ok=False` and an
  `error` message, rather than propagating as `IncompleteCollection`.

Output is tidy/long: one row per `(host, header_name, header_value)`, a
fixed column set. A wide format (one column per header) was rejected
because header sets vary per host and would shift the manifest-driven
schema. One host per page (cursor = index into the list), like
`endoflife.py`'s per-product paging, so a failure on host N doesn't
discard N-1 already-yielded pages; no thread-pool fan-out. Redirects are
**not** followed (`allow_redirects=False`): the named host is the asset,
so a 3xx is captured as-is with its `Location` as an ordinary header row.
Scheme and port are part of the host's identity, taken verbatim
(`https://h:8443` is not the same host as `https://h`). TLS is two-pass for `https://`: the
verified handshake is tried first, and only on `SSLError` does it retry
with `verify=False` (suppressing `InsecureRequestWarning`), recording the
verification failure reason in `tls_error` first. The nullable `secure`
column is null for `http://`, true if verification succeeded, false if it
fell back to insecure. Certificate facts (subject/issuer/expiry/SANs, which
`requests` doesn't expose) and cipher/protocol strength
(`sslyze`/`testssl.sh` territory) are out of scope.

## HCL BigFix

This collector uses raw `requests` against a self-hosted root server's REST
API, with no vendor SDK. `endpoint` is required (the root server's base URL
with its port, normally `:52311`); auth is HTTP Basic as a console
operator, whose visibility bounds every result. Every resource is one
Session Relevance query POSTed to `/api/query?output=json` rather than a
walk of the XML resource endpoints; each relevance tuple comes back as a
positional list and is zipped into a dict with its field names at fetch
time (`_QUERIES` declares each resource's field names and expressions
together). Optional inspectors are wrapped in `if exists ... then ...
else ""`, because one singular expression on a nonexistent object fails
the whole query. The `whose` kwarg is a relevance clause ANDed onto the
resource's default filter. TLS is collector-local by decision, not a
base-class concern: `ca_bundle` (PEM path) or `insecure` (mutually
exclusive) feed an explicit per-request `verify=`, since requests lets
`REQUESTS_CA_BUNDLE` silently override `session.verify` but never an
explicit `verify=`. Shared with `cyberark` via `collectors/_tls.py`
(`resolve_verify`) rather than `base.py`, by decision.

**Caveat:** built from HCL's public REST API
and relevance documentation with no live root server available. The
JSON tuple shape and inspector names are unverified, and
`fixlet_results` is one unpaginated request (`/api/query` has no paging)
with a 600s timeout. Verify against a real deployment before relying on
this collector.

## Qualys TotalAppSec tables

The TotalAppSec tables (`webapps`, `webapps_findings`,
`webapps_scans` in `qualys`, `collectors/qualys/webapps.py`) use raw
`requests` against the WAS v3 search API
(`/qps/rest/3.0/search/was/webapp`, `.../finding` and `.../wasscan`), with no
vendor SDK. Scan search is verbose so each scan carries its `summary`.
This is its own module rather than part of `fo_api.py`: WAS search is JSON over
POST with a `ServiceRequest` body, sharing only the host and Basic auth
with the `/fo/` API. WAS v4 (July 2026) was skipped because its public
reference was too thin to build against; subscription-level OAuth is
rejected by every WAS endpoint. Pagination is `hasMoreRecords` + `lastId`,
the next page re-sending the criteria plus `id GREATER lastId`;
more-records with no `lastId` raises rather than ending early with a
partial snapshot. QPS reports some failures as HTTP 200 with a
non-`SUCCESS` `responseCode`, so every body is checked. The `filters`
kwarg is a list of Qualys criteria dicts, passed through verbatim.
Qualys's search samples are XML; the JSON envelope comes from its separate
JSON-support page.

## Qualys Policy Compliance tables

The Policy Compliance tables (`compliance_*` in `qualys`, covering
Secure Configuration, `collectors/qualys/compliance.py`) are on the same
`/fo/` XML API as VMDR, so they reuse `fo_api.py`'s auth, 409 and
rate-limit handling, streaming XML-to-dict and `WARNING/URL` cursor. The
PCRS posture-streaming JSON API was rejected: it needs the gateway host and
JWT flow, and Qualys's docs contradict each other on whether its supported
versions still cover SCA. `compliance_policies` uses
`/api/4.0/fo/compliance/policy/` (v2/v3 EOL December 2026);
`compliance_policy_controls` is derived from its `CONTROL_LIST` (`CONTROL`
is in `fo_api.py`'s `_ALWAYS_LIST_TAGS`). `compliance_posture`
(`/api/2.0/fo/compliance/posture/info/`) requires a policy and only
truncates with a single `policy_id`, so it walks policies one at a time
with a `(policy index, follow-up URL)` cursor; policy ids come from
`compliance_policies` (`requires`) unless the `policy_ids` kwarg names
them. The policy id is injected into each posture record at fetch time,
and Qualys's `N/A` date placeholder is mapped to null there too. Exception
details aren't collected because the docs give no element names for them.

## Qualys Global AssetView / CSAM tables

The Global AssetView / CSAM tables (`assets`, `assets_software`,
`assets_open_ports` in `qualys`, `collectors/qualys/assets.py`) use raw
`requests` against the shared GAV/CSAM asset search API
(`POST /rest/2.0/search/am/asset`), with no vendor SDK. It lives on the
subscription's gateway host with JWT auth (`gateway.py`,
shared with Container Security). The gateway is derived from
`base_url` (`qualysapi.X` becomes `gateway.X`, with the two pre-`qgN`
platforms mapped explicitly); the optional `gateway_url` overrides it for
a private cloud platform, and an underivable one fails only these tables.
`POST {gateway}/auth` (`token=true`) returns the JWT as plain text,
fetched lazily on the first asset request so a subscription without CSAM
never logs in to the gateway. Tokens last four hours and are refreshed
ahead of expiry by `AssetsApi` itself (the base class's
`_token_expires_at` would re-authenticate every family); a 401 drops the
token and raises `UnauthorizedSignal`. Pagination is `pageSize` (max 300)
and `lastSeenAssetId`, with `hasMore` 1/0; more-assets with no
`lastSeenAssetId` raises rather than ending early. `assets_software` and
`assets_open_ports` are derived from `assets`' nested lists, so `assets`'
raw records are cached to disk. kwargs: `filters` (CSAM criteria, passed
through as the JSON filter body) and `asset_last_updated`.

## Qualys Container Security tables

The Container Security tables (`container_images`,
`container_image_repos`, `container_image_vulnerabilities`, `containers`,
`container_registries` in `qualys`, `collectors/qualys/containers.py`) use
raw `requests` against the Container Security API (`/csapi/v1.3/...`) on
the gateway, sharing the CSAM JWT through `gateway.py`, so collecting both
families logs in to the gateway once. Images and containers use the bulk
`/images/list` and `/containers/list` endpoints (`limit` 250, the next
page's full URL in a `Link: rel=next` header as the cursor) rather than
the paged `/images`/`/containers`, whose `pageNumber` x `pageSize` window
stops at 10,000 records. Registries are paged by `pageNumber`/`pageSize`
against `count`. `container_image_vulnerabilities` is derived from
per-image detail calls (`/images/{sha}`, fetched internally as
`container_image_details` via `_resumable_fanout`, 100 images per page),
since the list endpoints carry only per-severity counts; images whose
counts are all present and zero are skipped, and `container_images` is
`requires`-cached so the list is not fetched twice. Dates arrive as
epoch-millisecond strings and are converted to integers at fetch time for
the datetime columns only. kwargs: `filter` (CS QQL). Built from Qualys's
public references and Qualys-authored scripts (`Qualys/cs-container-reports`,
a Qualys engineer's `container_vuln_csv`), not a live subscription: verify
field names, and whether the bulk endpoints need a `filter`, against a real
tenant before relying on these tables.

## CyberArk Privileged Access Manager

The `cyberark` collector uses raw `requests`
against the PAM web services (`{base_url}/PasswordVault/API`), with no vendor
SDK. It is one collector for both deployments, by decision: the API surface is
the same, only auth differs, chosen by config. `identity_url` set selects
Privilege Cloud Shared Services, using an Identity OAuth confidential-client
service user exchanged at `/oauth2/platformtoken`, with `expires_in` driving
proactive refresh. `identity_url` is its own key because the Identity
tenant id often differs from the Privilege Cloud subdomain. Unset selects
the PVWA Logon API (`/API/auth/{logon_type}/Logon`, `concurrentSession`,
bare token in `Authorization`), re-authenticated on the 401 an inactivity
timeout produces. TLS uses the shared `collectors/_tls.py`. Passwords are
never retrieved. `accounts`/`safes` follow `nextLink` (relative to
`/PasswordVault/`) rather than counting against `count`, reported
unreliable for accounts. `safe_members` fans out one `nextLink`-paginated
call per safe via `_resumable_fanout`, with `safes` `requires`-cached.
**Caveat:** built from CyberArk's public references and third-party
integration docs with no live tenant; field names and the `nextLink`
shape need verifying. The service identity only sees safes it is a member
of, which bounds the snapshot.

## Proofpoint Security Awareness Training

The `proofpoint_sat` collector uses raw
`requests` against the PSAT (ZenGuide) Results API v0.3.0
(`https://<regional host>/api/reporting/v0.3.0`), with no vendor SDK. Auth is a static
API key in the `x-apikey-token` header. The host is region-specific with
no discovery, so `region` (`us`/`eu`/`ap`/`ca`/`in`, default `us`) picks
it; an unknown region raises at construction rather than silently falling
back to `us`. All five resources (`users`, `training`, `phishing`,
`cyberstrength`, `phishalarm`) are top-level report endpoints with a
JSON:API envelope. Rows are `{id, type, attributes}`, so every column
path is under `attributes.`. Pagination is `page[number]`/`page[size]`,
continuing while `links.next` is present or `meta.count` says rows
remain. `user_tag_enable=TRUE` is a default param so rows carry the
tenant's custom user tags; kwargs pass straight through in PSAT's
`filter[_...]` dialect and win. `phishing_extended` is left out: it is
disabled by default in tenants. **Caveat:** built from Proofpoint's
community `psat-api` client and third-party integration docs with no
live tenant; field names, date formats and the pagination envelope need
verifying.

## SentinelOne

Singularity Platform EDR/XDR, raw `requests` against the
tenant-scoped Management API (`https://<console>.sentinelone.net/web/api/v2.1`),
no vendor SDK. Auth is a static API token (`Authorization: ApiToken
<token>`), the same shape as AppOmni/Snyk/UpGuard (set the header), but
the token inherits the generating user's own role/scope rather than
being independently scoped at creation. The read-only shape is
"provision a dedicated, minimally-privileged viewer user, then generate
that user's token." `console_url` is required config, no cross-tenant
discovery, same shape as Wiz's `api_endpoint`. Pagination is one cursor
shape shared by every list endpoint (`{"pagination": {"nextCursor"},
"data": [...]}`). This is simpler than most collectors here: one `_fetch_page`
implementation serves every resource keyed only by endpoint path.
`threats` and `alerts` deliberately overlap (older endpoint-threat model
vs. newer unified XDR alert model). Both are included per explicit
instruction rather than picking one, to be revisited once verified
against a real tenant which one a given console actually populates.
`installed_applications` hits an already-paginated top-level endpoint
(filterable by `agentUuid`), not a per-agent fan-out, unlike Jamf's/
Intune's per-device detail calls. Deliberately out of scope: SentinelOne's
per-app CVE feed (`application-risks`, under the separately-licensed
Singularity Ranger Insights module, for the same reason that splits
CrowdStrike Falcon Cloud Security into `crowdstrike_cspm.py`) and every
response-action surface (agent disconnect/shutdown/uninstall, remote
script execution, STAR rules, blocklist management). Collection is
read-only.
**Caveat:** `MANIFEST` column paths were built from SentinelOne's public
API reference and third-party connectors (Cortex XSOAR, Brinqa, Vulcan
Cyber), not a live schema introspection, so it carries the same caveat as `wiz.py`,
`appomni.py`, `kandji.py`, and others above. `agents`/`threats` are
well-corroborated across multiple independent sources; `alerts`,
`sites`, and `groups` are lower confidence. Verify field names/nesting
against a real tenant's response before relying on this collector,
particularly for `alerts`.

## Cisco Meraki

Raw `requests` against Dashboard API v1 with a static bearer API key. Meraki
redirects some calls to another of its own hosts, and `requests` drops
`Authorization` on a cross-host redirect, so the collector keeps the header for
Meraki domains over HTTPS only; `Link` header pagination is held to the same
check. Organisation-wide resources walk one organisation and one API page at a
time, so `collect_page()` stays page-bounded. Per-network settings
(`appliance_firewall_rules`, `wireless_ssids`, `appliance_intrusion`,
`appliance_malware`) fan out over networks with the matching product type, three
workers by default (`max_workers`) because the rate limit of about 10 requests
per second is shared by every API client of the organisation. Intrusion and
malware settings depend on licensing, so a network answering HTTP 400 yields a
row with the reason in `error` instead of failing the resource. SSID pre-shared
keys and the network enrolment string are left out of the manifest.
**Caveat:** `MANIFEST` column paths were built from the API reference (version
1.77.0), not a live tenant. Verify them against a real organisation before
relying on this collector.

## AlphaESS

The AlphaESS Open API (`https://openapi.alphaess.com/api`) signs each request with
`SHA512(app_id + app_secret + timestamp)`; there is no token. Failures arrive as HTTP 200
with a `code` in the body, and 6053 ("too fast") is retried as a rate limit. Requests are
spaced 10 seconds apart, so dated resources cost about 10 seconds per system per day.

`uploadTime` is local wall-clock time with no offset, so `ALPHAESS_TIMEZONE` says which
zone it is in (default `UTC`). `popv` from `getEssList` is a configured value and can understate the array.
`getOneDateEnergyBySn` returns zeros, not an empty result, for dates with no history, while
`getOneDayPowerBySn` returns an empty list. Live-verified against one system.
