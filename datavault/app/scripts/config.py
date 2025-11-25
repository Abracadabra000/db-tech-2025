import json
import os
from dataclasses import dataclass
from datetime import timedelta
from typing import List


@dataclass(frozen=True)
class DbConfig:
    host: str
    port: int
    user: str
    password: str
    dbname: str


@dataclass(frozen=True)
class SourceDbConfig(DbConfig):
    name: str
    branch_key: int
    branch_code: str

    @property
    def key_offset(self) -> int:
        return self.branch_key * 1_000_000


@dataclass(frozen=True)
class TransferConfig:
    target: DbConfig
    sources: List[SourceDbConfig]
    poll_interval: timedelta
    batch_size: int
    run_once: bool


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "t", "yes", "y"}


def load_db_config_from_env() -> DbConfig:
    return DbConfig(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "5432")),
        user=os.getenv("DB_USER", "app"),
        password=os.getenv("DB_PASSWORD", "app"),
        dbname=os.getenv("DB_NAME", "dv"),
    )


def _default_sources() -> list[SourceDbConfig]:
    defaults = [
        {
            "name": "branch_west",
            "branch_key": 1,
            "branch_code": "WEST",
            "host": os.getenv("SOURCE_WEST_HOST", "localhost"),
            "port": int(os.getenv("SOURCE_WEST_PORT", "5433")),
            "user": os.getenv("SOURCE_WEST_USER", "app"),
            "password": os.getenv("SOURCE_WEST_PASSWORD", "app"),
            "dbname": os.getenv("SOURCE_WEST_DB", "branch_west"),
        },
        {
            "name": "branch_east",
            "branch_key": 2,
            "branch_code": "EAST",
            "host": os.getenv("SOURCE_EAST_HOST", "localhost"),
            "port": int(os.getenv("SOURCE_EAST_PORT", "5434")),
            "user": os.getenv("SOURCE_EAST_USER", "app"),
            "password": os.getenv("SOURCE_EAST_PASSWORD", "app"),
            "dbname": os.getenv("SOURCE_EAST_DB", "branch_east"),
        },
    ]
    return [
        SourceDbConfig(
            name=entry["name"],
            branch_key=int(entry["branch_key"]),
            branch_code=str(entry["branch_code"]),
            host=entry["host"],
            port=int(entry["port"]),
            user=entry["user"],
            password=entry["password"],
            dbname=entry["dbname"],
        )
        for entry in defaults
    ]


def load_source_configs_from_env() -> list[SourceDbConfig]:
    source_json = os.getenv("SOURCE_CONFIG_JSON")
    if not source_json:
        return _default_sources()

    try:
        raw_sources = json.loads(source_json)
    except json.JSONDecodeError as exc:
        raise ValueError("Invalid SOURCE_CONFIG_JSON value") from exc

    sources: list[SourceDbConfig] = []
    for entry in raw_sources:
        try:
            sources.append(
                SourceDbConfig(
                    name=str(entry["name"]),
                    branch_key=int(entry["branch_key"]),
                    branch_code=str(entry.get("branch_code", entry["name"]).upper()),
                    host=str(entry.get("host", "localhost")),
                    port=int(entry.get("port", 5432)),
                    user=str(entry.get("user", "app")),
                    password=str(entry.get("password", "app")),
                    dbname=str(entry.get("dbname")),
                )
            )
        except KeyError as exc:
            raise ValueError(f"Missing key {exc!s} in SOURCE_CONFIG_JSON entry") from exc
    return sources


def load_transfer_config_from_env() -> TransferConfig:
    poll_seconds = int(os.getenv("TRANSFER_POLL_INTERVAL_SECONDS", "30"))
    batch_size = max(50, int(os.getenv("TRANSFER_BATCH_SIZE", "500")))

    return TransferConfig(
        target=load_db_config_from_env(),
        sources=load_source_configs_from_env(),
        poll_interval=timedelta(seconds=poll_seconds),
        batch_size=batch_size,
        run_once=_env_bool("TRANSFER_RUN_ONCE", False),
    )


def get_seed_count() -> int:
    try:
        return max(1, int(os.getenv("SEED_COUNT", "25")))
    except ValueError:
        return 25

