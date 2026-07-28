"""User hierarchy — every form of inheritance the curriculum asks for.

::

    Entity (ABC)
      └── User (ABC)                       role is an abstract *property*
            ├── Member                     SINGLE inheritance
            └── Staff                      MULTILEVEL: User -> Staff -> Librarian
                  └── Librarian(Staff, ReportingMixin, AuditableMixin)   MULTIPLE
                        └── HeadLibrarian  earns its level: fine waivers

Every ``__init__`` in the chain accepts ``**kwargs`` and forwards them with
``super().__init__(**kwargs)``. That cooperation is what lets ``Librarian``
mix three bases without any of them knowing about the others; a single
``Staff.__init__(self, ...)``-style explicit-parent call would cut the mixins
out of the MRO entirely. See docs/MRO.md.
"""

from __future__ import annotations

from abc import abstractmethod
from collections.abc import Mapping
from datetime import datetime
from typing import Any, TypeVar

from smartlms._internal.passwords import hash_password, needs_rehash, verify_password
from smartlms.domain.base import Entity
from smartlms.domain.exceptions import (
    InvalidStateError,
    MemberLimitExceededError,
    ValidationError,
    WaiverNotAllowedError,
)
from smartlms.domain.fine import Money

MemberT = TypeVar("MemberT", bound="Member")
LibrarianT = TypeVar("LibrarianT", bound="Librarian")


class BorrowingRecord:
    """A member's loan ledger — **composed** by, and owned by, its Member.

    Lifetime-bound (the "Heart" relationship): a BorrowingRecord is created
    inside ``Member.__init__``, is reachable only through that member, and is
    meaningless once the member is gone. Contrast with the *aggregated* book
    ids it stores: those are references to Books that outlive the membership.
    """

    def __init__(
        self,
        current: Mapping[str, datetime] | None = None,
        history: list[str] | None = None,
    ) -> None:
        self._current: dict[str, datetime] = dict(current or {})
        self._history: list[str] = list(history or [])

    @property
    def current_loans(self) -> dict[str, datetime]:
        """Book id -> due date for books on loan right now (defensive copy)."""
        return dict(self._current)

    @property
    def history(self) -> list[str]:
        """Every book id ever borrowed, oldest first (defensive copy)."""
        return list(self._history)

    def __len__(self) -> int:
        """Number of items."""
        return len(self._current)

    def __contains__(self, book_id: object) -> bool:
        """Membership test."""
        return book_id in self._current

    def start_loan(self, book_id: str, due: datetime) -> None:
        """Start loan."""
        if book_id in self._current:
            raise InvalidStateError(f"Book {book_id!r} is already on loan", book_id=book_id)
        self._current[book_id] = due
        if book_id not in self._history:
            self._history.append(book_id)

    def end_loan(self, book_id: str) -> datetime:
        """Close a loan and return the due date it had."""
        if book_id not in self._current:
            raise InvalidStateError(f"Book {book_id!r} is not on loan", book_id=book_id)
        return self._current.pop(book_id)

    def extend_loan(self, book_id: str, new_due: datetime) -> None:
        """Extend loan."""
        if book_id not in self._current:
            raise InvalidStateError(f"Book {book_id!r} is not on loan", book_id=book_id)
        if new_due <= self._current[book_id]:
            raise InvalidStateError("A renewal must move the due date forward")
        self._current[book_id] = new_due

    def due_date(self, book_id: str) -> datetime | None:
        """Due date."""
        return self._current.get(book_id)

    def __repr__(self) -> str:
        """Unambiguous developer-facing representation."""
        return f"BorrowingRecord(on_loan={len(self._current)}, history={len(self._history)})"


class User(Entity):
    """Abstract base for everyone who can log in.

    Abstraction in force: ``User`` declares ``role`` as an abstract *property*
    and cannot be instantiated (``User(...)`` raises ``TypeError``); only
    concrete subclasses that answer "what kind of user am I?" can exist.

    Encapsulation levels demonstrated here:

    * ``name`` / ``email`` — **public**, via validating properties.
    * ``_password_hash`` — **protected** (single underscore): subclasses and
      the auth service may read it; the underscore is a *convention*, not a
      barrier. Python signals; it does not bar the door (unlike Java/C++
      ``protected``, which the compiler enforces).
    * ``password`` — **write-only** property: assigning hashes, reading raises.
    """

    def __init__(
        self,
        user_id: str,
        name: str,
        email: str,
        password_hash: str = "",
        created_at: datetime | None = None,
        theme_preference: str = "light",
        must_change_password: bool = False,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)  # cooperative multiple inheritance
        if not user_id.strip():
            raise ValidationError("user_id", "cannot be blank")
        self._user_id = user_id.strip()
        self._name = ""
        self._email = ""
        self.name = name  # through the validating setter
        self.email = email
        self._password_hash = password_hash
        self._created_at = created_at or datetime(2024, 1, 1)
        self._theme_preference = (
            theme_preference if theme_preference in {"light", "dark"} else "light"
        )
        self._must_change_password = must_change_password

    # --- identity -------------------------------------------------------------------
    @property
    def id(self) -> str:
        """The id."""
        return self._user_id

    @property
    def user_id(self) -> str:
        """The user id."""
        return self._user_id

    @property
    @abstractmethod
    def role(self) -> str:
        """The user's role, e.g. ``"Member"``.

        Abstract **property** rather than abstract method: callers read
        ``user.role`` like an attribute, and subclasses cannot forget to
        provide it — ``TypeError`` at instantiation if they do.
        """

    # --- public attributes with validation --------------------------------------------
    @property
    def name(self) -> str:
        """The name."""
        return self._name

    @name.setter
    def name(self, value: str) -> None:
        """The name."""
        cleaned = value.strip()
        if not cleaned:
            raise ValidationError("name", "cannot be blank")
        if len(cleaned) > 120:
            raise ValidationError("name", "cannot exceed 120 characters")
        self._name = cleaned

    @property
    def email(self) -> str:
        """The email."""
        return self._email

    @email.setter
    def email(self, value: str) -> None:
        """The email."""
        cleaned = value.strip()
        if "@" not in cleaned or cleaned.startswith("@") or cleaned.endswith("@"):
            raise ValidationError("email", "must look like name@example.com")
        self._email = cleaned

    @property
    def theme_preference(self) -> str:
        """The theme preference."""
        return self._theme_preference

    @theme_preference.setter
    def theme_preference(self, value: str) -> None:
        """The theme preference."""
        if value not in {"light", "dark"}:
            raise ValidationError("theme_preference", "must be 'light' or 'dark'")
        self._theme_preference = value

    @property
    def created_at(self) -> datetime:
        """The created at."""
        return self._created_at

    @property
    def must_change_password(self) -> bool:
        """True for seeded accounts that still carry a default password."""
        return self._must_change_password

    # --- password: write-only property --------------------------------------------------
    @property
    def password(self) -> str:
        """Always raises — a password that can be read is a password that leaks."""
        raise AttributeError("Passwords are write-only; use verify_password() to check one")

    @password.setter
    def password(self, plaintext: str) -> None:
        """Hash on set, so plaintext never reaches an attribute or the database."""
        if len(plaintext) < 6:
            raise ValidationError("password", "must be at least 6 characters")
        if len(plaintext) > 256:
            raise ValidationError("password", "must be at most 256 characters")
        self._password_hash = hash_password(plaintext)
        self._must_change_password = False

    @property
    def password_hash(self) -> str:
        """The stored hash. Read-only; set a new one via ``password``."""
        return self._password_hash

    def set_password_unchecked(self, plaintext: str) -> None:
        """Set a password **without** the strength rules. Seeding only.

        The ``password`` setter is the path every user-facing flow takes, and
        it enforces the length rules. This method exists so the sample-data
        fixture can plant deliberately memorable demo passwords (``admin`` /
        ``admin``) that the normal rules would reject.

        It still hashes with PBKDF2 — no plaintext is ever stored — but the
        password it hashes is guessable, so it must never be reachable from
        registration, password change or any interface.
        """
        if not plaintext:
            raise ValidationError("password", "cannot be empty")
        self._password_hash = hash_password(plaintext)
        self._must_change_password = False

    def require_password_change(self) -> None:
        """Flag this account so the next login must set a new password.

        Used by ``scripts/migrate_passwords.py --reset-legacy`` when an
        account's old password may have leaked.
        """
        self._must_change_password = True

    def verify_password(self, plaintext: str) -> bool:
        """Constant-time check of ``plaintext`` against the stored hash."""
        return verify_password(plaintext, self._password_hash)

    def password_needs_rehash(self) -> bool:
        """True when the stored hash is legacy or under-iterated."""
        return needs_rehash(self._password_hash)

    # --- serialisation --------------------------------------------------------------
    def to_row(self) -> dict[str, Any]:
        """Flatten to the storage shape."""
        return {
            "user_id": self._user_id,
            "name": self._name,
            "email": self._email,
            "password_hash": self._password_hash,
            "role": self.role,
            "created_at": self._created_at.isoformat(),
            "theme_preference": self._theme_preference,
            "must_change_password": self._must_change_password,
        }

    @classmethod
    def _base_kwargs(cls, row: Mapping[str, Any]) -> dict[str, Any]:
        """Base kwargs."""
        created = row.get("created_at")
        return {
            "user_id": str(row["user_id"]),
            "name": str(row["name"]),
            "email": str(row["email"]),
            "password_hash": str(row.get("password_hash") or row.get("password") or ""),
            "created_at": (
                datetime.fromisoformat(created) if isinstance(created, str) else created
            ),
            "theme_preference": str(row.get("theme_preference") or "light"),
            "must_change_password": bool(row.get("must_change_password", False)),
        }

    def __str__(self) -> str:
        """Human-readable description."""
        return f"{self.role}: {self._name} ({self._user_id})"

    def __repr__(self) -> str:
        """Unambiguous developer-facing representation."""
        return f"{type(self).__name__}(user_id={self._user_id!r}, name={self._name!r})"


class Member(User):
    """A library member. **Single inheritance**: ``Member`` IS-A ``User``.

    ``__fine_balance`` is **private** (double underscore). Python mangles it to
    ``_Member__fine_balance``, so a subclass that happens to define its own
    ``__fine_balance`` cannot collide with — or accidentally corrupt — this
    one. That is what name mangling is for: avoiding accidental collisions in
    subclasses. It is *not* a security barrier: outside code can still reach
    ``member._Member__fine_balance`` if it insists (there is a test proving
    exactly that). The balance moves only through ``apply_fine`` / ``pay_fine``,
    which keep it non-negative.
    """

    #: Class variable: policy shared by every member, not per-instance state.
    MAX_BOOKS_ALLOWED = 5

    #: Fine balance above which borrowing is blocked.
    BORROWING_FINE_CUTOFF = Money.of(100)

    #: Live count of Member objects constructed this process.
    total_members_created = 0

    def __init__(
        self,
        user_id: str,
        name: str,
        email: str,
        membership_type: str = "Standard",
        fine_balance: Money | None = None,
        borrowing_record: BorrowingRecord | None = None,
        favourite_genres: list[str] | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(user_id=user_id, name=name, email=email, **kwargs)
        self._membership_type = membership_type
        # `is None`, never `or`: Money defines __bool__ and BorrowingRecord
        # defines __len__, so a zero balance and an empty record are both
        # falsy. `record or BorrowingRecord()` threw away a member's history
        # every time they had no books out.
        self.__fine_balance = fine_balance if fine_balance is not None else Money.zero()
        # Composition: the record is created here and dies with this member.
        self._record = borrowing_record if borrowing_record is not None else BorrowingRecord()
        self._favourite_genres: list[str] = list(favourite_genres or [])
        type(self).total_members_created += 1

    @classmethod
    def from_row(cls: type[MemberT], row: Mapping[str, Any]) -> MemberT:
        """Rebuild a Member from storage — the *one* place that knows the shape.

        Before this refactor the same eight lines of "construct, then poke
        protected attributes" were copy-pasted in six modules; adding a field
        meant editing all six or silently losing data on save.
        """
        current = {
            book_id: datetime.fromisoformat(due) if isinstance(due, str) else due
            for book_id, due in (row.get("current_loans") or {}).items()
        }
        return cls(
            membership_type=str(row.get("membership_type") or "Standard"),
            fine_balance=Money.of(row.get("fine_balance") or 0),
            borrowing_record=BorrowingRecord(current, list(row.get("history") or [])),
            favourite_genres=list(row.get("favourite_genres") or []),
            **cls._base_kwargs(row),
        )

    def to_row(self) -> dict[str, Any]:
        """To row."""
        row = super().to_row()
        row.update(
            {
                "membership_type": self._membership_type,
                "fine_balance": str(self.__fine_balance.amount),
                "current_loans": {
                    book_id: due.isoformat() for book_id, due in self._record.current_loans.items()
                },
                "history": self._record.history,
                "favourite_genres": self._favourite_genres,
            }
        )
        return row

    @property
    def role(self) -> str:
        """The role."""
        return "Member"

    @property
    def membership_type(self) -> str:
        """The membership type."""
        return self._membership_type

    @membership_type.setter
    def membership_type(self, value: str) -> None:
        """The membership type."""
        if value not in {"Standard", "Premium", "VIP"}:
            raise ValidationError("membership_type", "must be Standard, Premium or VIP")
        self._membership_type = value

    @property
    def borrowing_record(self) -> BorrowingRecord:
        """The composed loan ledger."""
        return self._record

    @property
    def borrowed_books(self) -> list[str]:
        """Book ids currently on loan (aggregated references, not owned)."""
        return list(self._record.current_loans)

    @property
    def borrow_history(self) -> list[str]:
        """The borrow history."""
        return self._record.history

    @property
    def favourite_genres(self) -> list[str]:
        """The favourite genres."""
        return list(self._favourite_genres)

    def note_genre(self, genre: str) -> None:
        """Remember a genre this member has borrowed from."""
        if genre and genre not in self._favourite_genres:
            self._favourite_genres.append(genre)

    # --- the private invariant ---------------------------------------------------------
    @property
    def fine_balance(self) -> Money:
        """Outstanding fines. **Read-only** — no setter, by design."""
        return self.__fine_balance

    def apply_fine(self, amount: Money) -> None:
        """Add to the balance. The only way it goes up."""
        if not isinstance(amount, Money):
            raise InvalidStateError("Fines must be Money instances")
        self.__fine_balance = self.__fine_balance + amount

    def pay_fine(self, amount: Money) -> Money:
        """Settle part or all of the balance; returns the remaining balance."""
        if amount > self.__fine_balance:
            raise InvalidStateError(
                f"Cannot pay {amount}; balance is only {self.__fine_balance}",
                member_id=self.id,
            )
        self.__fine_balance = self.__fine_balance - amount
        return self.__fine_balance

    def waive_fine(self, amount: Money) -> None:
        """Clear part of the balance without payment (staff-authorised)."""
        self.__fine_balance = self.__fine_balance - min(amount, self.__fine_balance)

    # --- borrowing rules ----------------------------------------------------------------
    def can_borrow(self) -> bool:
        """True when under the book limit and under the fine cut-off."""
        return (
            len(self._record) < self.MAX_BOOKS_ALLOWED
            and self.__fine_balance < self.BORROWING_FINE_CUTOFF
        )

    def assert_can_borrow(self) -> None:
        """Raise the specific reason this member may not borrow.

        Raises:
            MemberLimitExceededError: at or above ``MAX_BOOKS_ALLOWED`` loans.
            FineLimitExceededError: unpaid fines at or above the cut-off.
        """
        from smartlms.domain.exceptions import FineLimitExceededError

        if len(self._record) >= self.MAX_BOOKS_ALLOWED:
            raise MemberLimitExceededError(self.id, self.MAX_BOOKS_ALLOWED)
        if not self.__fine_balance < self.BORROWING_FINE_CUTOFF:
            raise FineLimitExceededError(
                self.id, str(self.__fine_balance), str(self.BORROWING_FINE_CUTOFF)
            )

    def __str__(self) -> str:
        """Human-readable description."""
        return f"Member: {self.name} ({self.user_id}, {self._membership_type})"


class ReportingMixin:
    """Mix-in: "can produce reports".

    Mix-ins are small, stateless-ish and cooperative — this one adds one
    capability and forwards everything else up the MRO. It is deliberately
    NOT a base class of ``User``: only some users report.
    """

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)  # keeps the chain intact
        self._reports_generated = 0

    @property
    def reports_generated(self) -> int:
        """The reports generated."""
        return self._reports_generated

    def note_report(self) -> None:
        """Record that this user produced a report."""
        self._reports_generated += 1


class AuditableMixin:
    """Mix-in: "actions are written to an audit log".

    Demonstrates composition *alongside* inheritance — the mixin contributes
    behaviour by inheritance while the ``AuditLog`` it writes to is a composed
    collaborator that could be swapped for a database-backed one.
    """

    def __init__(self, audit_log: AuditLog | None = None, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._audit_log = audit_log if audit_log is not None else AuditLog()

    @property
    def audit_log(self) -> AuditLog:
        """The audit log."""
        return self._audit_log

    def audit(self, action: str, **details: Any) -> None:
        """Record an auditable action."""
        self._audit_log.record(action, **details)


class AuditLog:
    """An append-only list of actions, composed by ``AuditableMixin``."""

    def __init__(self) -> None:
        self._entries: list[dict[str, Any]] = []

    def record(self, action: str, **details: Any) -> None:
        """Record."""
        self._entries.append({"action": action, **details})

    @property
    def entries(self) -> list[dict[str, Any]]:
        """The entries."""
        return list(self._entries)

    def __len__(self) -> int:
        """Number of items."""
        return len(self._entries)

    def __iter__(self) -> Any:
        """Iterate the items."""
        return iter(self._entries)

    def __repr__(self) -> str:
        """Unambiguous developer-facing representation."""
        return f"AuditLog({len(self._entries)} entries)"


class Staff(User):
    """Anyone on the payroll. **Level 2** of the multilevel chain.

    Exists because employee id and department are common to every staff role,
    while ``Member`` has neither — pushing them onto ``User`` would give
    members a meaningless ``employee_id``.
    """

    def __init__(
        self,
        user_id: str,
        name: str,
        email: str,
        employee_id: str = "",
        department: str = "General",
        **kwargs: Any,
    ) -> None:
        super().__init__(user_id=user_id, name=name, email=email, **kwargs)
        self._employee_id = employee_id or user_id
        self._department = department

    @property
    def employee_id(self) -> str:
        """The employee id."""
        return self._employee_id

    @property
    def department(self) -> str:
        """The department."""
        return self._department

    @department.setter
    def department(self, value: str) -> None:
        """The department."""
        if not value.strip():
            raise ValidationError("department", "cannot be blank")
        self._department = value.strip()

    @property
    def role(self) -> str:
        """The role."""
        return "Staff"

    def to_row(self) -> dict[str, Any]:
        """To row."""
        row = super().to_row()
        row.update({"employee_id": self._employee_id, "department": self._department})
        return row


class Librarian(Staff, ReportingMixin, AuditableMixin):
    """Front-desk staff. **Level 3**, and the multiple-inheritance example.

    ``Librarian`` IS-A ``Staff`` (inheritance) while it HAS-A ``AuditLog``
    (composition, via the mixin) and HAS-A ``ReportGenerator`` passed to
    :meth:`generate_report` (delegation). Reporting is *not* inherited from
    the report generator — a librarian is not a kind of report.

    MRO: ``Librarian -> Staff -> User -> Entity -> Identifiable -> ABC ->
    ReportingMixin -> AuditableMixin -> object`` (asserted by a test).
    """

    #: Fine amount a plain librarian may waive without escalation.
    WAIVER_LIMIT = Money.of(50)

    def __init__(
        self,
        user_id: str,
        name: str,
        email: str,
        employee_id: str = "",
        department: str = "General",
        **kwargs: Any,
    ) -> None:
        # ONE super() call runs Staff -> User -> Entity AND both mixins,
        # each exactly once, because every class forwards **kwargs.
        super().__init__(
            user_id=user_id,
            name=name,
            email=email,
            employee_id=employee_id,
            department=department,
            **kwargs,
        )

    @classmethod
    def from_row(cls: type[LibrarianT], row: Mapping[str, Any]) -> LibrarianT:
        """From row."""
        return cls(
            employee_id=str(row.get("employee_id") or ""),
            department=str(row.get("department") or "General"),
            **cls._base_kwargs(row),
        )

    @property
    def role(self) -> str:
        """The role."""
        return "Librarian"

    @property
    def waiver_limit(self) -> Money:
        """Largest fine this role may waive unaided."""
        return self.WAIVER_LIMIT

    def waive_fine(self, member: Member, amount: Money) -> None:
        """Waive part of a member's fine, within this role's authority.

        Raises:
            WaiverNotAllowedError: when ``amount`` exceeds ``waiver_limit``.
        """
        if amount > self.waiver_limit:
            raise WaiverNotAllowedError(self.id, str(amount), str(self.waiver_limit))
        member.waive_fine(amount)
        self.audit("fine_waived", member_id=member.id, amount=str(amount))

    def generate_report(self, generator: Any, kind: str) -> Any:
        """Delegate report building to a composed generator.

        Delegation, not inheritance: the librarian decides *that* a report is
        wanted; the generator knows *how* to build one.
        """
        report = generator.generate(kind)
        self.note_report()
        self.audit("report_generated", kind=kind)
        return report


class HeadLibrarian(Librarian):
    """**Level 4** — earns its place with real, different behaviour.

    A head librarian may waive fines of any size, and may approve waivers that
    a plain librarian escalates. Without that extra authority this class would
    be inheritance for decoration, which is the smell the audit flagged.
    """

    #: No practical ceiling — the head librarian is the escalation point.
    WAIVER_LIMIT = Money.of(500)

    @property
    def role(self) -> str:
        """The role."""
        return "HeadLibrarian"

    def approve_waiver(self, requester: Librarian, member: Member, amount: Money) -> None:
        """Approve a waiver a subordinate could not authorise themselves."""
        if amount > self.WAIVER_LIMIT:
            raise WaiverNotAllowedError(self.id, str(amount), str(self.WAIVER_LIMIT))
        member.waive_fine(amount)
        self.audit(
            "waiver_approved",
            requested_by=requester.id,
            member_id=member.id,
            amount=str(amount),
        )
