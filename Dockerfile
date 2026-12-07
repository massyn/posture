# posture container image: runs posturecollect with settings taken from environment
# variables, and writes parquet files to /data.
#
#   docker run --rm --env-file .env -v "$PWD/output:/data" massyn/posture
#
# Dependencies come from requirements-docker.txt (hash-locked), which includes every
# optional extra (Tenable, Salesforce, Google, S3, GCS, BigQuery, Snowflake). The build
# backend that turns the source into a wheel is the only unpinned download.
FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    POSTURE_OUTPUT=/data

RUN useradd --create-home --uid 10001 posture \
    && mkdir /data \
    && chown posture /data

WORKDIR /build
COPY requirements-docker.txt ./
RUN pip install --require-hashes --only-binary :all: -r requirements-docker.txt

COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN pip install --no-deps . \
    && cd / \
    && rm -rf /build

USER posture
WORKDIR /data
VOLUME ["/data"]

# Arguments to "docker run" are passed to posturecollect, for example --include okta.
ENTRYPOINT ["posturecollect"]
