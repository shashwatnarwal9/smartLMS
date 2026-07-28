"""Populate the configured database with sample data.

    python scripts/seed.py [--force] [--random-passwords]

Equivalent to ``smartlms seed``. By default the password is the account name
(``admin`` / ``admin``); ``--random-passwords`` generates unguessable ones and
forces a change at first login.
"""

from __future__ import annotations

import argparse
import sys

from smartlms import SmartLMS
from smartlms.logging_setup import configure_logging
from smartlms.seed import seed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="reset accounts that exist")
    parser.add_argument(
        "--random-passwords", action="store_true", help="unguessable passwords, shown once"
    )
    args = parser.parse_args()

    configure_logging("INFO")
    app = SmartLMS.from_settings()
    try:
        created = seed(app, force=args.force, random_passwords=args.random_passwords)
    finally:
        app.close()

    if not created:
        print("Nothing to seed - the library already has data.")
        return 0
    print("Created accounts (passwords are shown once):")
    for user_id, password in created.items():
        print(f"  {user_id:<10} {password}")
    print("\nEach account must set a new password at first login.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
