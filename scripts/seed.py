"""Populate the configured database with sample data.

    python scripts/seed.py [--force]

Equivalent to ``smartlms seed``. Prints the generated passwords once; every
seeded account must change its password at first login.
"""

from __future__ import annotations

import argparse
import sys

from smartlms import SmartLMS
from smartlms.logging_setup import configure_logging
from smartlms.seed import seed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="recreate accounts that exist")
    args = parser.parse_args()

    configure_logging("INFO")
    app = SmartLMS.from_settings()
    try:
        created = seed(app, force=args.force)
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
