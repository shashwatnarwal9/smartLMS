"""Print what is in the database — a development convenience.

    python scripts/query_db.py [--db path/to/smartlms.db]

Uses the repositories rather than raw SQL, so it shows the same view the
application sees.
"""

from __future__ import annotations

import argparse
import sys

from smartlms.config import get_settings
from smartlms.logging_setup import configure_logging
from smartlms.persistence.sqlite import Database, SQLiteUnitOfWork


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default=None)
    parser.add_argument("--limit", type=int, default=15)
    args = parser.parse_args()

    configure_logging("WARNING")
    database = Database(args.db or get_settings().db_path)
    uow = SQLiteUnitOfWork(database)
    try:
        users = uow.users.list_all()
        books = uow.books.list_all()
        transactions = uow.transactions.list_all()
        requests = uow.requests.list_all()

        print("=" * 78)
        print(f"USERS ({len(users)})")
        print("=" * 78)
        print(f"{'ID':<14}{'Name':<24}{'Role':<16}{'Must change pw':<14}")
        for user in users[: args.limit]:
            print(f"{user.id:<14}{user.name:<24}{user.role:<16}{user.must_change_password!s:<14}")

        print("\n" + "=" * 78)
        print(f"BOOKS ({len(books)})")
        print("=" * 78)
        print(f"{'ID':<8}{'Title':<38}{'Genre':<24}{'Avail':<8}")
        for book in books[: args.limit]:
            print(
                f"{book.id:<8}{book.title[:36]:<38}{book.genre!s:<24}"
                f"{book.available_copies}/{book.total_copies}"
            )

        print("\n" + "=" * 78)
        print(f"TRANSACTIONS ({len(transactions)})")
        print("=" * 78)
        print(f"{'ID':<20}{'Type':<14}{'Book':<8}{'Member':<14}{'When':<20}")
        for txn in transactions[: args.limit]:
            print(
                f"{txn.id:<20}{txn.transaction_type:<14}{txn.book_id:<8}{txn.member_id:<14}"
                f"{txn.occurred_at:%Y-%m-%d %H:%M}"
            )

        print(
            f"\nRequests: {len(requests)}  |  open loans: "
            f"{len(uow.transactions.list_open_issues())}"
        )
        return 0
    finally:
        database.close()


if __name__ == "__main__":
    sys.exit(main())
