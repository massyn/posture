"""Generate markdown documentation for every registered collector and
storage backend.

Reads posture's own ``catalog()``/``storage_catalog()`` — never a hardcoded
source/resource/backend list — so the generated docs never drift out of
sync with what the library actually offers. Writes ``docs/collectors/index.md`` (one
row per collector), ``docs/storage/index.md`` (one row per backend), ``docs/collectors/
<source>.md`` (env vars, an example query, and the column schema for every
table) for each registered source, and ``docs/storage/<backend>.md`` (env
vars and a write example) for each registered storage backend.

Also checks ``docs/credentials/<source>.md`` for each registered source —
these are hand-written (not generated; see docs/contributing-credentials.md's "Writing credentials
runbooks" page) step-by-step guides for provisioning read-only
credentials in a real admin console. When one exists, ``docs/collectors/index.md``
links straight to it next to that source's entry; a source with no
credentials doc yet still generates fine, just without that link.

    python scripts/build_schema.py
"""

from pathlib import Path

from jinja2 import Environment

from posture import catalog, storage_catalog

_DOCS_DIR = Path("docs")
_COLLECTORS_DIR = _DOCS_DIR / "collectors"
_STORAGE_DIR = _DOCS_DIR / "storage"
_CREDENTIALS_DIR = _DOCS_DIR / "credentials"
_INDEX_PAGE = "index.md"

_env = Environment(trim_blocks=True, lstrip_blocks=True)

_INDEX_TEMPLATE = _env.from_string("""\
# Collectors

Reference for every supported source: its credentials runbook, and the tables it produces.

{% for source in sources %}\
## [{{ source.display_name }}]({{ source.name }}.md)
{% if source.credentials_doc %}

[Credentials](../credentials/{{ source.name }}.md)
{% endif %}

{% for resource in source.resources %}\
- [{{ resource.name }}]({{ source.name }}.md#{{ resource.name }})
{% endfor %}

{% endfor %}\
""")

_STORAGE_INDEX_TEMPLATE = _env.from_string("""\
# Storage backends

Reference for the backends posture can write to. See the [storage guide](../guide/storage.md) for modes, tenancy and schemas.

{% for backend in backends %}\
- [{{ backend.name }}]({{ backend.name }}.md)
{% endfor %}
""")

_CREDENTIALS_INDEX_TEMPLATE = _env.from_string("""# Credentials

For anyone provisioning access for a collector. Each runbook creates a read-only identity in the vendor's console and shows how to check it works.

{% for source in sources %}- [{{ source.display_name }}]({{ source.name }}.md)
{% endfor %}
""")

_COLLECTOR_TEMPLATE = _env.from_string("""\
# {{ source.display_name }}

For anyone collecting from {{ source.display_name }}: the configuration it needs and the columns of each table.

[Back to the index](index.md)

## Environment variables

{% if source.required_config %}\
| Config key | Environment variable |
| --- | --- |
{% for key, env_var in source.required_config.items() %}\
| `{{ key }}` | `{{ env_var }}` |
{% endfor %}
{% else %}\
No required configuration.
{% endif %}

{% if source.optional_config %}\
### Optional

| Config key | Environment variable |
| --- | --- |
{% for key, env_var in source.optional_config.items() %}\
| `{{ key }}` | `{{ env_var }}` |
{% endfor %}
{% endif %}

## Example

```python
from posture import CCM

ccm = CCM("{{ source.name }}")  # credentials from {{ source.required_config.values()|join(', ') if source.required_config else 'the environment' }}
{% for resource in source.resources %}
df = ccm.collect("{{ resource.name }}")
{% endfor %}
```

## Example: export every table to CSV

```python
from pathlib import Path

from posture import CCM

ccm = CCM("{{ source.name }}")  # credentials from {{ source.required_config.values()|join(', ') if source.required_config else 'the environment' }}

output_dir = Path("output")
output_dir.mkdir(exist_ok=True)

for table in ccm.tables():
    df = ccm.collect(table)
    df.to_csv(output_dir / f"{table}.csv", index=False)
```

## Tables

{% for resource in source.resources %}\
- [{{ resource.name }}](#{{ resource.name }})
{% endfor %}

{% for resource in source.resources %}\
### {{ resource.name }}

{% if resource.derived_from %}\
Derived from {% if resource.derived_from in resource_names %}[`{{ resource.derived_from }}`](#{{ resource.derived_from }}){% else %}`{{ resource.derived_from }}`{% endif %}. No separate network call.

{% endif %}\
| Column | Type |
| --- | --- |
{% for column in resource.columns %}\
| `{{ column }}` | `{{ resource.column_types[column] }}` |
{% endfor %}

{% endfor %}\
""")

_STORAGE_TEMPLATE = _env.from_string("""\
# {{ backend.class_name }}

For anyone writing collected data with the `{{ backend.name }}` backend: its configuration and a write example.

[Back to the index](index.md)

## Environment variables

{% if backend.required_config %}\
| Config key | Environment variable |
| --- | --- |
{% for key, env_var in backend.required_config.items() %}\
| `{{ key }}` | `{{ env_var }}` |
{% endfor %}
{% else %}\
No required configuration. Check the class docstring for constraints
required/optional flags can't express (e.g. Postgres requires either "dsn"
or discrete host/dbname/user/password, but each key alone is optional).
{% endif %}

{% if backend.optional_config %}\
### Optional

| Config key | Environment variable |
| --- | --- |
{% for key, env_var in backend.optional_config.items() %}\
| `{{ key }}` | `{{ env_var }}` |
{% endfor %}
{% endif %}

## Example

```python
from posture import write_storage

write_storage(df, "{{ backend.name }}", "table_name", config={{ backend.example_config }})
```

For a paginated collection, use `open_storage()` and call `write_page()` once per page instead:

```python
from posture import open_storage

store = open_storage("{{ backend.name }}", config={{ backend.example_config }})
for page in ccm.collect_page("table_name"):
    store.write_page(page, "table_name", mode="truncate")
```
""")


def _example_config(info: dict) -> str:
    """A config dict literal with this backend's own keys, so examples are real."""
    keys = list(info["required_config"]) or list(info["optional_config"])[:1]
    return "{" + ", ".join(f'"{key}": "..."' for key in keys) + "}"


def build() -> None:
    _COLLECTORS_DIR.mkdir(parents=True, exist_ok=True)
    _STORAGE_DIR.mkdir(parents=True, exist_ok=True)

    sources = []
    for name, info in catalog().items():
        resources = [
            {
                "name": resource,
                "derived_from": data["derived_from"],
                "columns": data["columns"],
                "column_types": data["column_types"],
            }
            for resource, data in sorted(info["resources"].items())
        ]
        sources.append(
            {
                "name": name,
                "display_name": info["display_name"],
                "required_config": info["required_config"],
                "optional_config": info["optional_config"],
                "resources": resources,
                "credentials_doc": (_CREDENTIALS_DIR / f"{name}.md").exists(),
            }
        )
    sources.sort(key=lambda s: s["display_name"].lower())

    backends = [
        {
            "name": name,
            "class_name": info["class_name"],
            "required_config": info["required_config"],
            "optional_config": info["optional_config"],
            "example_config": _example_config(info),
        }
        for name, info in sorted(storage_catalog().items())
    ]

    # newline="\n": write LF on every OS — Windows would otherwise translate to CRLF.
    (_COLLECTORS_DIR / _INDEX_PAGE).write_text(
        _INDEX_TEMPLATE.render(sources=sources), encoding="utf-8", newline="\n"
    )
    (_CREDENTIALS_DIR / _INDEX_PAGE).write_text(
        _CREDENTIALS_INDEX_TEMPLATE.render(
            sources=[s for s in sources if s["credentials_doc"]]
        ),
        encoding="utf-8",
        newline="\n",
    )
    (_STORAGE_DIR / _INDEX_PAGE).write_text(
        _STORAGE_INDEX_TEMPLATE.render(backends=backends),
        encoding="utf-8",
        newline="\n",
    )

    for source in sources:
        page = _COLLECTOR_TEMPLATE.render(
            source=source, resource_names={r["name"] for r in source["resources"]}
        )
        (_COLLECTORS_DIR / f"{source['name']}.md").write_text(
            page, encoding="utf-8", newline="\n"
        )

    for backend in backends:
        page = _STORAGE_TEMPLATE.render(backend=backend)
        (_STORAGE_DIR / f"{backend['name']}.md").write_text(
            page, encoding="utf-8", newline="\n"
        )

    missing_credentials = [s["name"] for s in sources if not s["credentials_doc"]]
    linked_credentials = len(sources) - len(missing_credentials)
    print(
        f"Wrote docs/collectors/index.md, {len(sources)} collector page(s) to docs/collectors/, "
        f"and {len(backends)} storage backend page(s) to docs/storage/ "
        f"({linked_credentials}/{len(sources)} linked to a docs/credentials/ page)"
    )
    if missing_credentials:
        print(
            f"Missing docs/credentials/<source>.md for: {', '.join(missing_credentials)}"
        )


if __name__ == "__main__":
    build()
