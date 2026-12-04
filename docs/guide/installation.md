# Installation

For anyone setting posture up for the first time.

```bash
pip install posture
```

A few storage backends have extra dependencies not installed by default. Install them
with the matching extra:

```bash
pip install posture[gcs]        # google-cloud-storage, for the "gcs" backend
pip install posture[s3]         # boto3, for the "s3" backend
pip install posture[bigquery]   # google-cloud-bigquery + pandas-gbq, for the "bigquery" backend
pip install posture[snowflake]  # snowflake-connector-python, for the "snowflake" backend
```

`posture` loads a `.env` file from the current directory (or a parent) automatically
on import, with no code changes needed. Variables already set in the environment always
take precedence over `.env` values. Each collector's required variables are listed
on its [collector page](../collectors/index.md), e.g.:

```
# .env
CROWDSTRIKE_CLIENT_ID=xxx
CROWDSTRIKE_CLIENT_SECRET=xxx
```
