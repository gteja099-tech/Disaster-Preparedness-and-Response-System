r"""Secure one-time platform administrator bootstrap CLI.

Never hardcodes passwords. Reads password from ``SAATHI_ADMIN_PASSWORD`` env var
or interactive ``getpass`` prompt.

Usage:
    .\.venv\Scripts\python.exe scripts\create_admin.py --email admin@example.com --name "Platform Admin"
"""

from __future__ import annotations

import argparse
import getpass
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(REPO_ROOT / ".env")

from saathi_api.security import hash_password, validate_email_address, validate_password_strength
from saathi_db import open_store


def main() -> int:
    parser = argparse.ArgumentParser(description="Create or promote a Saathi platform ADMIN account.")
    parser.add_argument("--email", required=True, help="Administrator email address")
    parser.add_argument("--name", default="Saathi Admin", help="Display name")
    args = parser.parse_args()

    try:
        email = validate_email_address(args.email)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    store = open_store(init_schema=True)
    try:
        existing = store.find_user(email)
        if existing is not None:
            uid = str(existing.get("id") or existing.get("_id"))
            store.set_user_role(uid, "ADMIN")
            print(f"Promoted existing account {email} ({uid}) to ADMIN role.")
            return 0

        password = os.environ.get("SAATHI_ADMIN_PASSWORD")
        if not password:
            password = getpass.getpass("Enter strong password for new ADMIN account: ")
            confirm = getpass.getpass("Confirm password: ")
            if password != confirm:
                print("ERROR: Passwords do not match.", file=sys.stderr)
                return 1

        try:
            validate_password_strength(password)
        except ValueError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1

        pw_hash = hash_password(password)
        created = store.users.create_user(email, pw_hash, name=args.name.strip()[:160], role="ADMIN")
        uid = str(created.get("id") or created.get("_id"))
        print(f"Created ADMIN account {email} ({uid}). Sign in at /admin/login.")
        return 0
    finally:
        store.close()


if __name__ == "__main__":
    raise SystemExit(main())
