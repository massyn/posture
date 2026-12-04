# Writing credentials runbooks

A collector's `MANIFEST`/`config_keys` document *what* config it needs;
they say nothing about *how* a technical team actually provisions a
read-only credential for it in the vendor's own admin console. That is a distinct
audience (whoever runs the source system, not whoever runs posture) with a
distinct need (click-by-click steps, not env var names). Every collector
**must** have a hand-written `docs/credentials/<source>.md`, with `<source>`
matching its registered name in `_SOURCES` (`src/posture/__init__.py`), the
same name `catalog()`/`docs/collectors/<source>.md` use. These are prose
runbooks, not generated: unlike `docs/collectors/index.md`/`docs/collectors/*.md`
(built from `catalog()` by `scripts/build_schema.py`; see "Regenerate
collector docs" in `CLAUDE.md`), there is no programmatic source of truth
for "which button to click in the Jamf console," so these are written and
maintained by hand.

Shape, established by the first batch of these pages (crowdstrike,
crowdstrike_cspm, jamf, servicenow, qualys, intune, mde):

- A back-link to the collector's generated doc page
  (`[Back to collector docs](../collectors/<source>.md)`).
- Numbered/bulleted steps through the vendor's admin console to create a
  dedicated, minimally-scoped (read-only wherever the vendor's own role
  model allows it) service identity (API client, service account, or app
  registration), naming it consistently (`CCM - Read Only`) so an auditor
  can recognise the same convention across vendors.
- A **Record the credentials** section as a table mapping each value to
  the exact collector config key and environment variable
  (`env_prefix` + `_` + key, upper-cased) it resolves to, so there is no
  translation step between "what the vendor console shows you" and "what
  you paste into config/`.env`."
- Where a vendor's own permission model has no read-only variant for some
  capability (e.g. MDE's `Alert.ReadWrite.All`, where Microsoft provides no
  read-only alerts scope), that's called out explicitly rather than left
  looking like an oversight.
- Where multiple collectors share one underlying identity (Intune and MDE
  share one Azure AD app registration via `_azure_oauth.py`), each
  collector still gets its own self-contained page (a team standing up
  only one of the two shouldn't have to read the other's doc), but each
  cross-references the other for the "provision one identity for both"
  shortcut, and each permission table only lists the scopes that
  collector's own resources need.

`scripts/build_schema.py` checks `docs/credentials/<source>.md` for every
registered source while generating docs: when the file exists, the
generated `docs/collectors/index.md` entry gets a direct "Credentials" link straight
to it, alongside the link to `docs/collectors/<source>.md`. That's the one
place it's linked from. `docs/collectors/<source>.md` (the generated
schema/env-var page) deliberately does not repeat it, since anyone landing
there arrived from the index and already saw it. `build_schema.py`
surfacing the gap in its own stdout is not enough on its own: it was
missed twice in a row for a freshly-added collector regardless (nobody
reads a build script's stdout as a gate). So
`tests/test_catalog.py::test_every_registered_source_has_a_credentials_doc`
asserts every name `catalog()` returns has a matching
`docs/credentials/<source>.md`, and fails the suite (and therefore CI) when
one is missing. **Adding a collector without its credentials page is not a
"finish it later" gap: it fails `pytest` outright**, in the same commit,
not a follow-up PR. Do not fabricate a credentials page's steps from
guesswork the way `MANIFEST` caveats elsewhere in this file are sometimes
tolerated (built from public docs, not live-verified). A wrong click-path
is actively misleading to someone provisioning real production access,
worse than no page at all. If the vendor's console can't be verified yet,
write the page anyway from the best available public admin-API docs and
flag the specific unverified steps inline, rather than skipping the page
and leaving the test failing. Do not merge a new collector with a
red test suite either way.
