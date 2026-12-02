from __future__ import annotations

import argparse
import asyncio
import getpass
import os
import re
import sys
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.config import ConfigurationError, Settings, validate_v3_database_url
from app.db import Database
from app.local_sessions import HASHER, PASSWORD_MAXIMUM, PASSWORD_MINIMUM, normalize_username


async def provision(tenant_slug: str, tenant_name: str, username: str, password_hash: str) -> bool:
    url = validate_v3_database_url(os.getenv("MONITORAI_V3_MIGRATION_DATABASE_URL"))
    if url is None:
        raise ConfigurationError("Set the dedicated V3 migration database URL")
    database = Database(url)
    try:
        async with asyncio.timeout(20), database.transaction() as connection:
            revision = await connection.scalar(text("SELECT version_num FROM public.alembic_version"))
            if revision != Settings(database_url=None, frontend_dist=None).expected_revision:
                raise ConfigurationError("Apply the current V3 migrations before bootstrapping")
            await connection.execute(
                text("SELECT pg_advisory_xact_lock(hashtextextended(:lock_name, 0))"),
                {"lock_name": f"monitorai-v3-bootstrap:{tenant_slug}"},
            )
            found = (await connection.execute(text("""
                SELECT t.slug, m.role_key
                FROM public.local_account AS a JOIN public.tenant AS t ON t.id = a.tenant_id
                JOIN public.membership AS m ON m.tenant_id = a.tenant_id AND m.principal_id = a.principal_id
                WHERE a.username = :username
            """), {"username": username})).mappings().one_or_none()
            if found:
                if found["slug"] == tenant_slug and found["role_key"] == "administrator":
                    return False
                raise ConfigurationError("The username is already assigned")
            tenant = await connection.scalar(text("""
                INSERT INTO public.tenant (slug, name)
                VALUES (:slug, :name)
                ON CONFLICT (slug) DO NOTHING RETURNING id
            """), {"slug": tenant_slug, "name": tenant_name})
            if tenant is None:
                # The CLI is for original setup. Subsequent user changes go through
                # the tenant administrator and its audited API.
                raise ConfigurationError("Workspace already exists. Use its administrator to manage users.")
            principal = uuid4()
            await connection.execute(text("""
                INSERT INTO public.principal (id, issuer, subject) VALUES (:id, 'local', :subject)
            """), {"id": principal, "subject": str(principal)})
            await connection.execute(text("""
                INSERT INTO public.membership (tenant_id, principal_id, role_key)
                VALUES (:tenant, :id, 'administrator')
            """), {"tenant": tenant, "id": principal})
            await connection.execute(text("""
                INSERT INTO public.local_account (tenant_id, principal_id, username, password_hash)
                VALUES (:tenant, :id, :username, :digest)
            """), {"tenant": tenant, "id": principal, "username": username, "digest": password_hash})
            return True
    finally:
        await database.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Create the initial V3 workspace administrator")
    parser.add_argument("--tenant-slug", required=True)
    parser.add_argument("--tenant-name", required=True)
    parser.add_argument("--username", required=True)
    parser.add_argument("--password-stdin", action="store_true")
    args = parser.parse_args()
    try:
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,79}", args.tenant_slug):
            raise ValueError("Use a 2–80 character lowercase workspace slug")
        name = args.tenant_name.strip()
        if not 1 <= len(name) <= 120 or any(ord(char) < 32 or ord(char) == 127 for char in name):
            raise ValueError("Enter a valid workspace name")
        username = normalize_username(args.username)
        if args.password_stdin:
            password = sys.stdin.readline(PASSWORD_MAXIMUM + 3).rstrip("\r\n")
        else:
            if not sys.stdin.isatty():
                raise ValueError("Use a terminal or pipe the password with --password-stdin")
            password = getpass.getpass("Initial administrator password: ")
            if password != getpass.getpass("Confirm password: "):
                raise ValueError("Passwords do not match")
        if not PASSWORD_MINIMUM <= len(password) <= PASSWORD_MAXIMUM:
            raise ValueError(f"Use a password of {PASSWORD_MINIMUM}–{PASSWORD_MAXIMUM} characters")
        created = asyncio.run(provision(args.tenant_slug, name, username, HASHER.hash(password)))
    except (ValueError, ConfigurationError) as error:
        print(str(error), file=sys.stderr)
        return 1
    except (OSError, SQLAlchemyError, TimeoutError):
        print("V3 bootstrap failed. Check the migration database and workspace configuration.", file=sys.stderr)
        return 1
    print("Initial administrator created." if created else "Initial administrator already exists.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
