"""Which adapters an install uses: PLATFORM=gcp (default) or vps.

  gcp   BigQuery (GCP_PROJECT, BQ_DATASET), Firestore, Cloud Storage (RAW_BUCKET, optional)
  vps   one Postgres database (DATABASE_URL, DB_SCHEMA=secondwind), files in DATA_DIR/raw (DATA_DIR=/data)

The bot and the collector ask this module for their adapters instead of naming a cloud. Each
platform imports only its own libraries, so a VPS image runs without the Google packages.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

PLATFORMS = ("gcp", "vps")


def _sources(env: Mapping[str, str]) -> list[str]:
    return [s.strip() for s in env.get("DATA_SOURCES", "").split(",") if s.strip()]


class GCP:
    name = "gcp"

    def __init__(self, env: Mapping[str, str]) -> None:
        self.env = env

    def prepare(self) -> None:
        """Tables and views are made by Terraform."""

    def reader(self, user_id: str):
        from secondwind.adapters.warehouse.bigquery_reader import BigQueryReader
        return BigQueryReader(self.env["GCP_PROJECT"], self.env["BQ_DATASET"], user_id)

    def state_store(self):
        from secondwind.adapters.state.firestore import FirestoreStore
        return FirestoreStore(self.env["GCP_PROJECT"])

    def model_writer(self, user_id: str):
        from secondwind.adapters.warehouse.model_writer import BigQueryModelWriter
        return BigQueryModelWriter(self.env["GCP_PROJECT"], self.env["BQ_DATASET"], user_id)

    def ingest_state(self, writer, user_id: str):
        from secondwind.adapters.warehouse.ingest_state import IngestState
        return IngestState(writer.client, writer.table("ingest_state"), user_id)

    def raw_bucket(self):
        if not self.env.get("RAW_BUCKET"):
            return None
        from google.cloud import storage  # type: ignore[attr-defined]  # namespace package
        return storage.Client(project=self.env["GCP_PROJECT"]).bucket(self.env["RAW_BUCKET"])


class VPS:
    name = "vps"

    def __init__(self, env: Mapping[str, str]) -> None:
        self.env = env
        self.schema = env.get("DB_SCHEMA", "").strip() or "secondwind"
        self.data_dir = Path(env.get("DATA_DIR", "").strip() or "/data")

    @property
    def url(self) -> str:
        url = self.env.get("DATABASE_URL", "").strip()
        if not url:
            raise ValueError("DATABASE_URL is not set (PLATFORM=vps keeps everything in Postgres)")
        return url

    def prepare(self) -> None:
        """Creates or updates the tables and views; safe on every start."""
        from secondwind.adapters.postgres.schema import migrate
        migrate(self.url, self.schema, _sources(self.env))

    def reader(self, user_id: str):
        from secondwind.adapters.postgres.reader import PostgresReader
        return PostgresReader(self.url, self.schema, user_id)

    def state_store(self):
        from secondwind.adapters.postgres.state import PostgresStore
        return PostgresStore(self.url, self.schema)

    def model_writer(self, user_id: str):
        from secondwind.adapters.postgres.writer import PostgresModelWriter
        return PostgresModelWriter(self.url, self.schema, user_id)

    def ingest_state(self, writer, user_id: str):
        from secondwind.adapters.postgres.writer import PostgresIngestState
        return PostgresIngestState(self.url, self.schema, user_id)

    def raw_bucket(self):
        from secondwind.adapters.blob.local import LocalBucket
        return LocalBucket(self.data_dir / "raw")


def for_env(env: Mapping[str, str]) -> GCP | VPS:
    name = (env.get("PLATFORM", "") or "gcp").strip()
    if name == "gcp":
        return GCP(env)
    if name == "vps":
        return VPS(env)
    raise ValueError(f"unknown PLATFORM {name!r} (known: {', '.join(PLATFORMS)})")
