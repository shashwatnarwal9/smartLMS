"""Sample data for a fresh installation.

Seeded accounts use **the account name as the password** (``admin`` / ``admin``,
``member1`` / ``member1``) so a demo or a viva needs no password wrangling.
Pass ``random_passwords=True`` (``smartlms seed --random-passwords``) to get
unguessable ones printed once instead.

Two things keep this from being the hole the old code had:

* it applies to *seeded sample data only* — registration and password change
  still enforce the strength rules, and nothing here is shipped as a real
  account for a deployed instance;
* the passwords are still salted PBKDF2 hashes in the database, never plaintext.

If you put this on a network, run ``smartlms seed --random-passwords`` (or
``scripts/migrate_passwords.py --reset-legacy``) first. The README says so too.
"""

from __future__ import annotations

import logging
import secrets

from smartlms.app import SmartLMS
from smartlms.domain.book import ISBN, Book, Genre
from smartlms.domain.exceptions import SmartLMSError
from smartlms.domain.user import User

logger = logging.getLogger(__name__)


def _bootstrap_password() -> str:
    """A throwaway password used only to get an account created.

    ``AuthService.register_*`` validates password strength, which is right for
    real registrations. Seeding immediately replaces this with the demo (or
    random) password, so this value never survives the call.
    """
    return secrets.token_urlsafe(12)


#: (book_id, title, author, isbn, genre, year, copies, description)
SAMPLE_BOOKS: tuple[tuple[str, str, str, str, Genre, int, int, str], ...] = (
    (
        "B001",
        "Python Programming",
        "John Smith",
        "9780306406157",
        Genre.PROGRAMMING,
        2023,
        5,
        "A comprehensive guide to Python programming.",
    ),
    (
        "B002",
        "Data Structures",
        "Alice Brown",
        "9781593279288",
        Genre.COMPUTER_SCIENCE,
        2022,
        3,
        "Introduction to data structures and algorithms.",
    ),
    (
        "B003",
        "Machine Learning",
        "David Lee",
        "9780262035613",
        Genre.AI_ML,
        2024,
        4,
        "Fundamentals of machine learning.",
    ),
    (
        "B004",
        "Web Development",
        "Sarah Wilson",
        "9781491952023",
        Genre.WEB_DEVELOPMENT,
        2023,
        6,
        "Modern web development practices.",
    ),
    (
        "B005",
        "Database Systems",
        "Michael Chen",
        "9780321197849",
        Genre.DATABASE,
        2022,
        4,
        "Database design and management.",
    ),
    (
        "B006",
        "The Great Gatsby",
        "F. Scott Fitzgerald",
        "9780743273565",
        Genre.FICTION,
        1925,
        2,
        "A classic American novel.",
    ),
    (
        "B007",
        "1984",
        "George Orwell",
        "9780451524935",
        Genre.FICTION,
        1949,
        3,
        "Dystopian classic about surveillance and truth.",
    ),
    (
        "B008",
        "To Kill a Mockingbird",
        "Harper Lee",
        "9780061120084",
        Genre.FICTION,
        1960,
        2,
        "An American classic on justice and childhood.",
    ),
    (
        "B009",
        "Clean Code",
        "Robert C. Martin",
        "9780132350884",
        Genre.PROGRAMMING,
        2008,
        5,
        "A handbook of agile software craftsmanship.",
    ),
    (
        "B010",
        "Design Patterns",
        "Gang of Four",
        "9780201633610",
        Genre.PROGRAMMING,
        1994,
        4,
        "Elements of reusable object-oriented software.",
    ),
    (
        "B011",
        "The Art of Computer Programming",
        "Donald Knuth",
        "9780201896831",
        Genre.COMPUTER_SCIENCE,
        1968,
        3,
        "Fundamental algorithms.",
    ),
    (
        "B012",
        "Introduction to Algorithms",
        "Thomas Cormen",
        "9780262033848",
        Genre.COMPUTER_SCIENCE,
        2009,
        4,
        "The standard algorithms reference.",
    ),
    (
        "B013",
        "JavaScript: The Good Parts",
        "Douglas Crockford",
        "9780596517748",
        Genre.PROGRAMMING,
        2008,
        5,
        "The elegant subset of JavaScript.",
    ),
    (
        "B014",
        "Pride and Prejudice",
        "Jane Austen",
        "9780141439518",
        Genre.FICTION,
        1813,
        3,
        "A classic English romance.",
    ),
    (
        "B015",
        "The Catcher in the Rye",
        "J. D. Salinger",
        "9780316769488",
        Genre.FICTION,
        1951,
        2,
        "A coming-of-age novel.",
    ),
    (
        "B016",
        "Deep Learning",
        "Ian Goodfellow",
        "9780262337373",
        Genre.AI_ML,
        2016,
        4,
        "A comprehensive introduction to deep learning.",
    ),
    (
        "B017",
        "The Pragmatic Programmer",
        "Andrew Hunt",
        "9780201616224",
        Genre.PROGRAMMING,
        1999,
        5,
        "A journey to mastery in software development.",
    ),
    (
        "B018",
        "The Lord of the Rings",
        "J. R. R. Tolkien",
        "9780618640157",
        Genre.FANTASY,
        1954,
        3,
        "The epic fantasy trilogy.",
    ),
    (
        "B019",
        "Harry Potter and the Philosopher's Stone",
        "J. K. Rowling",
        "9780747532699",
        Genre.FANTASY,
        1997,
        6,
        "The first Harry Potter novel.",
    ),
    (
        "B020",
        "System Design Interview",
        "Alex Xu",
        "9798664653403",
        Genre.COMPUTER_SCIENCE,
        2020,
        4,
        "An insider's guide to system design interviews.",
    ),
    (
        "B021",
        "Assessing Energy Infrastructure Damage",
        "Energy Infrastructure Team",
        "9781234567897",
        Genre.ENERGY_INFRASTRUCTURE,
        2024,
        3,
        "Evaluating structural integrity and estimating repair costs.",
    ),
    (
        "B022",
        "Securing Alternative Energy Supplies",
        "Energy Infrastructure Team",
        "9781234567903",
        Genre.ENERGY_INFRASTRUCTURE,
        2024,
        3,
        "Renewable options for uninterrupted supply.",
    ),
    (
        "B023",
        "Emergency Repairs and Infrastructure Restoration",
        "Energy Infrastructure Team",
        "9781234567910",
        Genre.ENERGY_INFRASTRUCTURE,
        2024,
        3,
        "Prioritising critical stations and post-repair inspection.",
    ),
    (
        "B024",
        "Ensuring Stable Energy Flow to Critical Sectors",
        "Energy Infrastructure Team",
        "9781234567927",
        Genre.ENERGY_INFRASTRUCTURE,
        2024,
        4,
        "Healthcare, transport and communications first.",
    ),
    (
        "B025",
        "Budget Proposal for Energy Service Restoration",
        "Energy Infrastructure Team",
        "9781234567934",
        Genre.ENERGY_INFRASTRUCTURE,
        2024,
        2,
        "Budget planning for restoration.",
    ),
)

#: (user_id, name, email, membership type)
SAMPLE_MEMBERS = (
    ("member1", "John Doe", "john@example.com", "Standard"),
    ("member2", "Jane Smith", "jane@example.com", "Premium"),
    ("member3", "Bob Johnson", "bob@example.com", "VIP"),
)


def seed(app: SmartLMS, *, force: bool = False, random_passwords: bool = False) -> dict[str, str]:
    """Populate an empty library with sample books and accounts.

    Args:
        app: The application core to seed.
        force: Reset accounts that already exist instead of skipping them.
        random_passwords: Generate unguessable passwords and require a change
            at first login, instead of using the account name as the password.

    Returns:
        ``{user_id: password}`` for every account created or reset.
    """
    created: dict[str, str] = {}
    now = app.clock.now()

    for book_id, title, author, isbn, genre, year, copies, description in SAMPLE_BOOKS:
        if app.uow.books.get(book_id) is not None and not force:
            continue
        try:
            app.inventory.add_book(
                Book(
                    book_id=book_id,
                    title=title,
                    author=author,
                    isbn=ISBN(isbn),
                    genre=genre,
                    publication_year=year,
                    total_copies=copies,
                    description=description,
                    created_at=now,
                )
            )
        except SmartLMSError as error:  # e.g. duplicate ISBN in the sample list
            logger.warning("Skipping sample book %s: %s", book_id, error)

    accounts: list[tuple[str, str, str, str, bool]] = [
        ("admin", "Head Librarian", "admin@example.com", "", True),
        *[(uid, name, email, kind, False) for uid, name, email, kind in SAMPLE_MEMBERS],
    ]
    for user_id, name, email, kind, is_staff in accounts:
        existing = app.uow.users.get(user_id)
        if existing is not None and not force:
            continue
        # Demo default: the password is the account name. `set_password_unchecked`
        # skips the strength rules that (correctly) reject "admin"; registration
        # and password change still go through the validating `password` setter.
        password = secrets.token_urlsafe(12) if random_passwords else user_id
        user: User
        if existing is not None:
            user = existing  # force=True: keep the account, reset its password
        else:
            user = (
                app.auth.register_librarian(
                    user_id, name, email, _bootstrap_password(), employee_id="EMP001", head=True
                )
                if is_staff
                else app.auth.register_member(
                    user_id, name, email, _bootstrap_password(), membership_type=kind
                )
            )
        user.set_password_unchecked(password)
        if random_passwords:
            user.require_password_change()
        with app.uow:
            app.uow.users.save(user)
        created[user_id] = password

    return created
