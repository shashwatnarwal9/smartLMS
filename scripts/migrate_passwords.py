"""Upgrade a pre-refactor database in place.

    python scripts/migrate_passwords.py [--db path/to/smartlms.db] [--reset-legacy]

What it does:

1. Runs the schema migration (``password`` -> ``password_hash``, member
   ``borrowed_books`` -> ``current_loans`` with real due dates, transaction
   ``data`` -> ``payload``).
2. Reports which accounts still carry the old unsalted SHA-256 hash. Those
   are upgraded to PBKDF2 automatically on the owner's next successful login,
   so no one is locked out.
3. With ``--reset-legacy``, assigns each of those accounts a fresh random
   password (printed once) and forces a change at next login — use this if
   the old passwords may have leaked, which they have if the account still
   uses the published ``admin123`` / ``pass123``.
"""

from __future__ import annotations

import argparse
import secrets
import sys

from smartlms._internal.passwords import is_legacy_hash
from smartlms.config import get_settings
from smartlms.logging_setup import configure_logging
from smartlms.persistence.sqlite import Database, SQLiteUnitOfWork


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default=None, help="database path (default: from settings)")
    parser.add_argument(
        "--reset-legacy", action="store_true", help="give legacy accounts new random passwords"
    )
    args = parser.parse_args()

    configure_logging("INFO")
    settings = get_settings()
    database = Database(args.db or settings.db_path)
    uow = SQLiteUnitOfWork(database)
    try:
        print(f"Database: {database.path}")
        print("Schema migrated to the current version.")

        legacy = [u for u in uow.users.list_all() if is_legacy_hash(u.password_hash)]
        if not legacy:
            print("No accounts are using the old unsalted hash format.")
            return 0

        print(f"\n{len(legacy)} account(s) still use unsalted SHA-256:")
        for user in legacy:
            print(f"  {user.id:<12} ({user.role})")

        if not args.reset_legacy:
            print(
                "\nThese are upgraded to PBKDF2 automatically at next login."
                "\nRe-run with --reset-legacy to force new passwords now."
            )
            return 0

        print("\nNew passwords (shown once):")
        for user in legacy:
            password = secrets.token_urlsafe(12)
            user.password = password
            user.require_password_change()
            with uow:
                uow.users.save(user)
            print(f"  {user.id:<12} {password}")
        print("\nEach account must set a new password at next login.")
        return 0
    finally:
        database.close()


if __name__ == "__main__":
    sys.exit(main())
