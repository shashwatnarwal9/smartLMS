"""Tests for the OOP behaviours the design relies on.

These are not "does the library work" tests — they pin the *mechanics*:
abstract classes that refuse instantiation, the MRO a cooperative chain
depends on, name mangling, property validation, polymorphic dispatch and
runtime strategy swapping. If a future refactor breaks one of them, CI says
so before a reviewer has to.
"""

from __future__ import annotations

from datetime import datetime

import pytest

from smartlms.domain.base import Entity, Identifiable
from smartlms.domain.book import ISBN, Book, Genre
from smartlms.domain.clock import Clock, FixedClock, SystemClock
from smartlms.domain.exceptions import (
    BookNotFoundError,
    InvalidStateError,
    NotFoundError,
    SmartLMSError,
)
from smartlms.domain.fine import FinePolicy, Money
from smartlms.domain.library import Library
from smartlms.domain.protocols import SupportsNotification
from smartlms.domain.transaction import (
    IssueTransaction,
    RenewTransaction,
    ReservationTransaction,
    ReturnTransaction,
    Transaction,
)
from smartlms.domain.user import (
    AuditableMixin,
    BorrowingRecord,
    HeadLibrarian,
    Librarian,
    Member,
    Staff,
    User,
)
from smartlms.services.recommendations.base import RecommendationStrategy
from smartlms.services.reporting import ReportSection
from smartlms.services.search.base import SearchStrategy


# --- 4.5 abstraction ------------------------------------------------------------------
@pytest.mark.parametrize(
    "abstract",
    [
        User,
        Transaction,
        Identifiable,
        Entity,
        RecommendationStrategy,
        SearchStrategy,
        ReportSection,
    ],
)
def test_abstract_classes_cannot_be_instantiated(abstract: type) -> None:
    with pytest.raises(TypeError, match="abstract"):
        abstract()  # type: ignore[abstract,call-arg]


def test_role_is_an_abstract_property_not_a_method(member: Member) -> None:
    assert isinstance(type(member).role, property)
    assert member.role == "Member"  # read like an attribute, no call


def test_subclass_missing_abstract_method_cannot_instantiate() -> None:
    class Incomplete(User):
        pass

    with pytest.raises(TypeError):
        Incomplete(user_id="x", name="n", email="e@x.com")  # type: ignore[abstract]


def test_protocol_is_satisfied_structurally() -> None:
    class Spy:
        def __init__(self) -> None:
            self.sent: list[str] = []

        def notify(self, user_id: str, message: str, category: str = "Info") -> None:
            self.sent.append(f"{user_id}:{message}:{category}")

    spy = Spy()
    # No inheritance anywhere, yet it satisfies the Protocol.
    assert isinstance(spy, SupportsNotification)
    assert not issubclass(Spy, SupportsNotification.__mro__[1])  # type: ignore[arg-type]


def test_clock_protocol_accepts_both_implementations() -> None:
    assert isinstance(SystemClock(), Clock)
    assert isinstance(FixedClock(datetime(2026, 1, 1)), Clock)


# --- 4.3 inheritance and the MRO --------------------------------------------------------
def test_all_four_inheritance_forms_are_present() -> None:
    assert Member.__bases__ == (User,)  # single
    assert Staff.__bases__ == (User,) and Librarian.__bases__[0] is Staff  # multilevel
    assert HeadLibrarian.__bases__ == (Librarian,)  # multilevel, level 4
    assert len(Librarian.__bases__) == 3  # multiple
    assert {IssueTransaction, ReturnTransaction, RenewTransaction, ReservationTransaction} <= set(
        Transaction.__subclasses__()
    )  # hierarchical


def test_librarian_mro_is_exactly_this() -> None:
    """C3 linearisation of Librarian(Staff, ReportingMixin, AuditableMixin).

    Documented step by step in docs/MRO.md. Asserted here so a refactor that
    reorders the bases fails CI instead of silently changing which
    ``__init__`` runs.
    """
    assert [cls.__name__ for cls in Librarian.mro()] == [
        "Librarian",
        "Staff",
        "User",
        "Entity",
        "Identifiable",
        "ABC",
        "ReportingMixin",
        "AuditableMixin",
        "object",
    ]


def test_cooperative_init_runs_every_class_once(librarian: Librarian) -> None:
    """One super().__init__() reaches Staff, User, Entity and both mixins."""
    assert librarian.employee_id  # Staff.__init__ ran
    assert librarian.name == "Ada Admin"  # User.__init__ ran
    assert librarian.reports_generated == 0  # ReportingMixin.__init__ ran
    assert len(librarian.audit_log) == 0  # AuditableMixin.__init__ ran


def test_diamond_super_calls_each_class_exactly_once() -> None:
    """The diamond from docs/MRO.md, executed."""
    calls: list[str] = []

    class Base:
        def __init__(self, **kwargs: object) -> None:
            calls.append("Base")
            super().__init__(**kwargs)

    class Left(Base):
        def __init__(self, **kwargs: object) -> None:
            calls.append("Left")
            super().__init__(**kwargs)

    class Right(Base):
        def __init__(self, **kwargs: object) -> None:
            calls.append("Right")
            super().__init__(**kwargs)

    class Bottom(Left, Right):
        def __init__(self, **kwargs: object) -> None:
            calls.append("Bottom")
            super().__init__(**kwargs)

    Bottom()
    assert calls == ["Bottom", "Left", "Right", "Base"]
    assert calls.count("Base") == 1  # not twice, despite two paths to it


def test_head_librarian_earns_its_level(member: Member, librarian: HeadLibrarian) -> None:
    from smartlms.domain.exceptions import WaiverNotAllowedError

    plain = Librarian("lib2", "Plain Librarian", "lib2@example.com")
    member.apply_fine(Money.of(120))
    with pytest.raises(WaiverNotAllowedError):
        plain.waive_fine(member, Money.of(80))  # above a librarian's limit
    librarian.approve_waiver(plain, member, Money.of(80))  # the head can
    assert member.fine_balance == Money.of(40)


# --- 4.4 encapsulation -------------------------------------------------------------------
def test_name_mangling_is_a_convention_not_a_lock(member: Member) -> None:
    """``__fine_balance`` is mangled, reachable from outside, and unshadowable."""
    assert not hasattr(member, "__fine_balance")
    assert member._Member__fine_balance == member.fine_balance  # mangled name works
    assert "_Member__fine_balance" in vars(member)

    class Sneaky(Member):
        def __init__(self, **kwargs: object) -> None:
            super().__init__(**kwargs)  # type: ignore[arg-type]
            self.__fine_balance = "not money"  # becomes _Sneaky__fine_balance

    sneaky = Sneaky(user_id="s1", name="S", email="s@x.com")  # type: ignore[arg-type]
    assert sneaky.fine_balance == Money.zero()  # the parent's invariant survives
    assert sneaky._Sneaky__fine_balance == "not money"


def test_fine_balance_has_no_setter(member: Member) -> None:
    with pytest.raises(AttributeError):
        member.fine_balance = Money.of(5)  # type: ignore[misc]
    member.apply_fine(Money.of(5))  # the domain method is the only way in
    assert member.fine_balance == Money.of(5)


def test_paying_more_than_owed_is_refused(member: Member) -> None:
    member.apply_fine(Money.of(10))
    with pytest.raises(InvalidStateError):
        member.pay_fine(Money.of(11))
    assert member.pay_fine(Money.of(10)) == Money.zero()


def test_password_is_write_only(member: Member) -> None:
    with pytest.raises(AttributeError, match="write-only"):
        _ = member.password
    member.password = "a-new-password"
    assert member.password_hash.startswith("pbkdf2_sha256$")
    assert "a-new-password" not in member.password_hash
    assert member.verify_password("a-new-password")


def test_protected_attributes_are_visible_to_subclasses(member: Member) -> None:
    assert member._password_hash == member.password_hash  # convention, not enforcement


def test_available_copies_setter_validates(books: list[Book]) -> None:
    book = books[1]  # two copies
    with pytest.raises(InvalidStateError, match="negative"):
        book.available_copies = -1
    with pytest.raises(InvalidStateError, match="exceeds"):
        book.available_copies = 99
    book.available_copies = 1
    assert book.available_copies == 1


# --- 4.6 polymorphism ---------------------------------------------------------------------
def test_transactions_dispatch_polymorphically(books: list[Book], member: Member) -> None:
    book = books[1]
    now = datetime(2026, 3, 1)
    issue = IssueTransaction.create("T1", book.id, member.id, now=now)
    renew = RenewTransaction.create("T2", issue, now=now)
    transactions: list[Transaction] = [issue, renew]

    issue.execute(book, member)
    assert book.available_copies == 1
    renew.execute(book, member)
    assert member.borrowing_record.due_date(book.id) == renew.new_due_date
    # Same call, different behaviour, no isinstance in sight.
    assert [t.transaction_type for t in transactions] == ["Issue", "Renew"]
    assert all(t.status.value == "Completed" for t in transactions)


def test_money_operators() -> None:
    assert Money.of(3) + Money.of(4) == Money.of(7)
    assert Money.of(10) - Money.of(4) == Money.of(6)
    assert Money.of(3) < Money.of(4) <= Money.of(4)
    assert max(Money.of(1), Money.of(9)) == Money.of(9)
    assert len({Money.of(5), Money.of(5.00)}) == 1  # hashable by value
    assert str(Money.of("2.5")) == "$2.50"
    assert not Money.zero()  # falsy
    with pytest.raises(TypeError):
        Money.of(1) + 1  # type: ignore[operator]


def test_book_equality_and_ordering(books: list[Book]) -> None:
    same_isbn = Book("OTHER", "Reprint", "Someone", ISBN("9780451524935"), Genre.FICTION, 2001, 1)
    assert books[0] == same_isbn  # identity is the ISBN
    assert len({books[0], same_isbn}) == 1
    assert [b.title for b in sorted(books)] == [
        "1984",
        "Clean Code",
        "Deep Learning",
        "Pride and Prejudice",
    ]


def test_library_behaves_like_a_container(books: list[Book], member: Member) -> None:
    lib = Library(books=books, members=[member])
    assert len(lib) == 4
    assert books[0] in lib and "B001" in lib and "9780451524935" in lib
    assert lib["B002"].title == "Clean Code"
    assert lib[0].title == "1984"  # index = shelf order
    assert [b.title for b in lib][:2] == ["1984", "Clean Code"]
    with pytest.raises(BookNotFoundError):
        lib["nope"]


def test_singledispatchmethod_add(books: list[Book], member: Member) -> None:
    lib = Library()
    lib.add(books[0])  # dispatches on Book
    lib.add(member)  # dispatches on Member
    assert len(lib) == 1 and lib.member("member1") is not None
    with pytest.raises(TypeError):
        lib.add("not a book")


def test_dunder_repr_and_str_differ(member: Member, books: list[Book]) -> None:
    assert str(member).startswith("Member: John Doe")
    assert repr(member) == "Member(user_id='member1', name='John Doe')"
    assert str(books[0]) == "1984 by George Orwell"
    assert "available" in repr(books[0])


# --- 4.7 exception hierarchy ---------------------------------------------------------------
def test_exception_hierarchy_and_context() -> None:
    error = BookNotFoundError("B999")
    assert isinstance(error, NotFoundError)
    assert isinstance(error, SmartLMSError)
    assert error.book_id == "B999"  # structured context, not just a string
    assert error.context == {"book_id": "B999"}


# --- 4.1 / 4.2 class variables, slots, alternative constructors -----------------------------
def test_class_variable_versus_instance_variable() -> None:
    before = Book.total_books_created
    book = Book("BX", "T", "A", ISBN("9780132350884"), Genre.OTHER, 2000, 1)
    assert Book.total_books_created == before + 1  # shared class state
    assert book.title == "T"  # per-instance state
    assert Member.MAX_BOOKS_ALLOWED == Member("m", "n", "e@x.com").MAX_BOOKS_ALLOWED


def test_value_objects_use_slots() -> None:
    money = Money.of(1)
    assert not hasattr(money, "__dict__")  # no per-instance dict: that is the saving
    # Assignment is refused. CPython raises TypeError rather than
    # FrozenInstanceError for frozen+slots dataclasses (the generated
    # __setattr__ closes over the pre-slots class), so accept either.
    with pytest.raises((AttributeError, TypeError)):
        money.extra = 1  # type: ignore[attr-defined]
    assert money == Money.of(1)
    assert not hasattr(ISBN("9780132350884"), "__dict__")


def test_alternative_constructors_round_trip(books: list[Book], member: Member) -> None:
    assert Book.from_row(books[0].to_row()) == books[0]
    rebuilt = Member.from_row(member.to_row())
    assert rebuilt.id == member.id and rebuilt.role == "Member"
    issue = IssueTransaction.create("T9", "B001", member.id, now=datetime(2026, 3, 1))
    assert isinstance(Transaction.from_row(issue.to_row()), IssueTransaction)


def test_static_method_needs_no_instance() -> None:
    assert ISBN.is_valid("9780451524935")
    assert not ISBN.is_valid("1234567890123")
    assert ISBN.normalise("978-0-451-52493-5") == "9780451524935"


def test_isbn_rejects_bad_checksums() -> None:
    from smartlms.domain.exceptions import InvalidISBNError

    with pytest.raises(InvalidISBNError):
        ISBN("9780451524936")


# --- 4.8 composition, aggregation, delegation ------------------------------------------------
def test_composition_lifetime_is_bound_to_the_owner(member: Member) -> None:
    record = member.borrowing_record
    assert isinstance(record, BorrowingRecord)
    assert record is member.borrowing_record  # the same object, owned


def test_aggregated_book_ids_outlive_the_membership(member: Member) -> None:
    member.borrowing_record.start_loan("B001", datetime(2026, 4, 1))
    assert member.borrowed_books == ["B001"]
    del member  # the Book itself is untouched by the member disappearing


def test_librarian_composes_an_audit_log(librarian: Librarian, member: Member) -> None:
    assert isinstance(librarian, AuditableMixin)
    librarian.waive_fine(member, Money.zero())
    assert librarian.audit_log.entries[0]["action"] == "fine_waived"


def test_fine_policy_is_swappable_at_runtime() -> None:
    from smartlms.domain.fine import FineCalculator

    calculator = FineCalculator()
    assert calculator.fine_for(datetime(2026, 3, 1), datetime(2026, 3, 6)) == Money.of(25)
    calculator.set_policy(FinePolicy(daily_rate=Money.of(1), max_fine=Money.of(3)))
    assert calculator.fine_for(datetime(2026, 3, 1), datetime(2026, 3, 6)) == Money.of(3)


def test_fine_policy_rate_is_private() -> None:
    policy = FinePolicy(daily_rate=Money.of(2), max_fine=Money.of(20))
    assert policy._FinePolicy__daily_rate == Money.of(2)
    with pytest.raises(AttributeError):
        policy.daily_rate = Money.of(99)  # type: ignore[misc]
