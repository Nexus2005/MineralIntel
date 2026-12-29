"""Discover the correct Supabase Supavisor pooler region for this project.

Why this exists
---------------
Supabase's dashboard offers a "Direct connection" string:

    postgresql://postgres:[PASSWORD]@db.<project-ref>.supabase.co:5432/postgres

That host is **IPv6-only**. On any machine without an IPv6 route the connection
fails with ``WinError 10051 (network is unreachable)`` - which looks like a
firewall problem but is actually a missing route.

The IPv4 alternative is the Supavisor pooler:

    <prefix>-<region>.pooler.supabase.com    user: postgres.<project-ref>

but the region is not shown in that panel, and a *wrong* region does not fail
cleanly - it returns::

    FATAL: (ENOTFOUND) tenant/user postgres.<ref> not found

which is easily misread as a credential error. Probing the combinations in
parallel finds the one region that actually hosts the tenant.

Usage
-----
Set the database password in the environment, then run:

    $env:SUPA_PW = "<database-password>"
    backend\\.venv\\Scripts\\python.exe scripts\\find_pooler_region.py

A "TENANT EXISTS, auth failed" result also identifies the right region.
Never commit the password; use .env.
"""

from __future__ import annotations

import concurrent.futures as futures
import os

import psycopg

import sys

PROJECT_REF = os.environ.get("SUPABASE_PROJECT_REF", "").strip()
DATABASE = "postgres"

# Supabase's pooler runs in AWS regions. "aws-0"/"aws-1" are the two host prefixes in
# use across project generations.
REGIONS = [
    "ap-south-1",
    "ap-south-2",
    "ap-southeast-1",
    "ap-southeast-2",
    "ap-northeast-1",
    "ap-northeast-2",
    "ap-east-1",
    "us-east-1",
    "us-east-2",
    "us-west-1",
    "us-west-2",
    "eu-central-1",
    "eu-central-2",
    "eu-west-1",
    "eu-west-2",
    "eu-west-3",
    "eu-north-1",
    "sa-east-1",
    "ca-central-1",
    "me-central-1",
]


def probe(combo: tuple[str, str, int]) -> tuple[str, int, str]:
    """Try one pooler host/port. Classifies rather than raising, so a scan is never aborted."""
    prefix, region, port = combo
    host = f"{prefix}-{region}.pooler.supabase.com"
    try:
        connection = psycopg.connect(
            host=host,
            port=port,
            dbname=DATABASE,
            user=f"postgres.{PROJECT_REF}",
            password=os.environ["SUPA_PW"],
            connect_timeout=6,
            sslmode="require",
        )
        with connection.cursor() as cursor:
            cursor.execute("select current_database(), current_user, version()")
            database, user, version = cursor.fetchone()
        connection.close()
        return host, port, f"SUCCESS db={database} user={user} {version.split(',')[0]}"
    except Exception as exc:  # noqa: BLE001 - every failure mode is data here
        message = str(exc).splitlines()[0]
        if "not found" in message:
            return host, port, "no-tenant-here"
        if "password authentication failed" in message.lower():
            return host, port, f"TENANT EXISTS, auth failed: {message[:90]}"
        return host, port, f"other: {message[:90]}"


def main() -> int:
    if not PROJECT_REF:
        print("Set SUPABASE_PROJECT_REF (and SUPA_PW) in your environment first.", file=sys.stderr)
        return 2
    if "SUPA_PW" not in os.environ:
        print("Set SUPA_PW in your environment first.", file=sys.stderr)
        return 2
    combos = [
        (prefix, region, port)
        for region in REGIONS
        for prefix in ("aws-0", "aws-1")
        for port in (5432, 6543)
    ]
    print(f"probing {len(combos)} pooler host/port combinations in parallel...")

    interesting: list[tuple[str, int, str]] = []
    with futures.ThreadPoolExecutor(max_workers=40) as executor:
        for result in executor.map(probe, combos):
            if result[2] != "no-tenant-here":
                interesting.append(result)

    print(f"\nresults ({len(interesting)} of {len(combos)} hosts had a tenant):")
    for host, port, verdict in sorted(interesting):
        print(f"  {host}:{port} -> {verdict}")
    if not interesting:
        print("  none - copy the string from the dashboard instead:")
        print("  Supabase -> Project Settings -> Database -> Connection string -> Session pooler")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())