"""Command line entry point: ``python -m smartlms`` / ``smartlms``.

Subcommands:

* ``desktop`` (default) — launch the Tkinter app.
* ``web`` — run the Flask development server.
* ``seed`` — create sample books and accounts, printing the generated passwords.
* ``inspect`` — print a summary of what is in the database.
"""

from __future__ import annotations

import argparse
import sys

from smartlms.app import SmartLMS
from smartlms.config import get_settings
from smartlms.logging_setup import configure_logging


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser."""
    parser = argparse.ArgumentParser(prog="smartlms", description="Smart Library Management System")
    parser.add_argument("--version", action="store_true", help="print the version and exit")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("desktop", help="launch the Tkinter desktop app (default)")
    web = sub.add_parser("web", help="run the Flask development server")
    web.add_argument("--host", default=None)
    web.add_argument("--port", type=int, default=None)
    seed_cmd = sub.add_parser("seed", help="populate the database with sample data")
    seed_cmd.add_argument("--force", action="store_true", help="reset accounts that exist")
    seed_cmd.add_argument(
        "--random-passwords",
        action="store_true",
        help="use unguessable passwords and force a change at first login",
    )
    sub.add_parser("inspect", help="summarise the current database")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the CLI. Returns the process exit code."""
    args = build_parser().parse_args(argv)
    if args.version:
        from smartlms import __version__

        print(f"smartlms {__version__}")  # noqa: T201 - CLI output
        return 0

    settings = get_settings()
    configure_logging(settings.log_level, settings.log_file)
    command = args.command or "desktop"

    if command == "web":
        from smartlms.interfaces.web import create_app

        app = create_app(settings=settings)
        app.run(
            host=args.host or settings.web_host,
            port=args.port or settings.web_port,
            debug=settings.debug,
        )
        return 0

    core = SmartLMS.from_settings(settings)
    try:
        if command == "seed":
            from smartlms.seed import seed

            created = seed(core, force=args.force, random_passwords=args.random_passwords)
            if not created:
                print("Nothing to seed - the library already has data.")  # noqa: T201
                print("Re-run with --force to reset the sample accounts.")  # noqa: T201
                return 0
            if args.random_passwords:
                print("Created accounts (these passwords are shown once):")  # noqa: T201
                for user_id, password in created.items():
                    print(f"  {user_id:<10} {password}")  # noqa: T201
                print("\nEach account must set a new password at first login.")  # noqa: T201
            else:
                print("Created accounts - the password is the account name:")  # noqa: T201
                for user_id in created:
                    print(f"  {user_id:<10} {user_id}")  # noqa: T201
                print(  # noqa: T201
                    "\nThese are demo credentials. Before putting this on a network,"
                    "\nre-seed with: smartlms seed --force --random-passwords"
                )
            return 0

        if command == "inspect":
            books = core.uow.books.list_all()
            print(f"Database: {core.settings.db_path}")  # noqa: T201
            print(f"  titles       : {len(books)}")  # noqa: T201
            print(f"  copies       : {sum(b.total_copies for b in books)}")  # noqa: T201
            print(f"  available    : {sum(b.available_copies for b in books)}")  # noqa: T201
            print(f"  users        : {len(core.uow.users.list_all())}")  # noqa: T201
            print(f"  transactions : {len(core.uow.transactions.list_all())}")  # noqa: T201
            print(f"  open loans   : {len(core.uow.transactions.list_open_issues())}")  # noqa: T201
            print(f"  overdue      : {len(core.inventory.overdue_items())}")  # noqa: T201
            return 0

        from smartlms.interfaces.desktop import run_desktop

        run_desktop(core)
        return 0
    finally:
        core.close()


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
