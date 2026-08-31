from __future__ import annotations

from argparse import ArgumentParser
from dataclasses import dataclass

from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from relink.runtime import create_cognitive_kernel
from relink.settings import Settings
from relink.storage.db import create_engine


REQUIRED_TABLES = (
    "subjects",
    "sources",
    "objects",
    "relations",
    "analyses",
    "goals",
    "tasks",
    "actions",
    "schedules",
    "pack_installations",
)


@dataclass(frozen=True)
class DatabaseCheckResult:
    ok: bool
    postgres_version: str
    missing_tables: list[str]


def check_database(engine: Engine) -> DatabaseCheckResult:
    with engine.connect() as connection:
        postgres_version = connection.execute(text("select version()")).scalar_one()
        tables = set(
            connection.execute(
                text(
                    "select table_name from information_schema.tables "
                    "where table_schema = 'public'"
                )
            ).scalars().all()
        )

    missing_tables = [table for table in REQUIRED_TABLES if table not in tables]
    return DatabaseCheckResult(
        ok=not missing_tables,
        postgres_version=str(postgres_version),
        missing_tables=missing_tables,
    )


def _print_database_check(result: DatabaseCheckResult) -> None:
    print(f"PostgreSQL: {result.postgres_version}")
    if result.missing_tables:
        print("missing tables: " + ", ".join(result.missing_tables))
    else:
        print("schema: ok")


def _cognitive_kernel(settings: Settings):
    config = settings.embedding_config
    if config is None:
        raise RuntimeError("embedding configuration is required")
    return create_cognitive_kernel(
        engine=create_engine(settings.database_url),
        embedding_config=config,
    )


def main(argv: list[str] | None = None) -> int:
    parser = ArgumentParser(prog="relink")
    subparsers = parser.add_subparsers(dest="command")
    db = subparsers.add_parser("db")
    db_subparsers = db.add_subparsers(dest="db_command")
    db_subparsers.add_parser("check")
    embeddings = subparsers.add_parser("embeddings")
    embeddings_subparsers = embeddings.add_subparsers(dest="embeddings_command")
    backfill = embeddings_subparsers.add_parser("backfill")
    backfill.add_argument("--batch-size", type=int, default=100)
    args = parser.parse_args(argv)

    if args.command == "db" and args.db_command == "check":
        try:
            result = check_database(create_engine(Settings().database_url))
        except SQLAlchemyError as exc:
            print(f"database check failed: {exc.__class__.__name__}")
            return 1
        _print_database_check(result)
        return 0 if result.ok else 1

    if args.command == "embeddings" and args.embeddings_command == "backfill":
        try:
            settings = Settings()
            if settings.embedding_config is None:
                print("embedding configuration is required")
                return 1
            result = _cognitive_kernel(settings).backfill_embeddings(
                batch_size=args.batch_size
            )
        except (RuntimeError, SQLAlchemyError, ValidationError) as exc:
            print(str(exc))
            return 1
        print(f"attempted: {result.attempted}")
        print(f"updated: {result.updated}")
        print(f"failed: {result.failed}")
        return 0 if result.failed == 0 else 1

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
