# Architecture

SmartLMS is a layered application. The rule that keeps it honest is one-way
dependency flow:

```
interfaces  →  services  →  domain
                  ↓            ↑
            persistence.repository (ports)
                  ↑
            persistence.sqlite / persistence.memory (adapters)
```

`services` depend on the repository **abstractions**, never on SQLite. That is
what lets the same service code run against a real database in production and
against dictionaries in the tests, and it is enforced by
[`tests/test_architecture.py`](../tests/test_architecture.py), which parses every
module and fails CI if an import points the wrong way.

## Package diagram

```mermaid
graph TD
    subgraph interfaces
        WEB[interfaces.web<br/>Flask blueprints]
        DESK[interfaces.desktop<br/>Tkinter screens]
        CLI[__main__<br/>argparse]
    end
    APP[app.SmartLMS<br/>composition root]
    subgraph services
        AUTH[auth]
        INV[inventory]
        REQ[requests]
        NOTIF[notifications]
        REP[reporting]
        ANA[analytics]
        SEARCH[search/*]
        RECS[recommendations/*]
    end
    subgraph persistence
        PORTS[repository<br/>ABC ports]
        SQLITE[sqlite adapter]
        MEM[memory adapter]
    end
    subgraph domain
        ENT[book · user · transaction<br/>request · fine · library]
        EXC[exceptions]
        PROTO[protocols · clock]
    end
    CFG[config · logging_setup]
    INT[_internal<br/>passwords · ids]

    WEB --> APP
    DESK --> APP
    CLI --> APP
    APP --> AUTH & INV & REQ & NOTIF & REP & ANA & SEARCH & RECS
    APP --> SQLITE
    AUTH & INV & REQ & NOTIF & REP & ANA --> PORTS
    AUTH & INV & REQ & NOTIF & REP & ANA & SEARCH & RECS --> ENT
    SQLITE --> PORTS
    MEM --> PORTS
    SQLITE --> ENT
    MEM --> ENT
    ENT --> EXC
    ENT --> PROTO
    ENT --> INT
    APP --> CFG
```

Read the arrows as "imports". Note what is **absent**: nothing points from
`domain` upward, and nothing points from `services` at `sqlite`.

## Domain class diagram

```mermaid
classDiagram
    class Identifiable {
        <<abstract>>
        +id: str
    }
    class Entity {
        <<abstract>>
        +__eq__() bool
        +__hash__() int
    }
    class User {
        <<abstract>>
        #_password_hash: str
        +role: str
        +password: str (write-only)
        +verify_password() bool
    }
    class Member {
        +MAX_BOOKS_ALLOWED: int
        -__fine_balance: Money
        +borrowing_record: BorrowingRecord
        +apply_fine(Money)
        +pay_fine(Money) Money
        +assert_can_borrow()
    }
    class Staff {
        +employee_id: str
        +department: str
    }
    class Librarian {
        +WAIVER_LIMIT: Money
        +waive_fine(Member, Money)
        +generate_report(generator, kind)
    }
    class HeadLibrarian {
        +approve_waiver(Librarian, Member, Money)
    }
    class ReportingMixin {
        <<mixin>>
        +reports_generated: int
    }
    class AuditableMixin {
        <<mixin>>
        +audit(action, **details)
    }
    class AuditLog {
        +record(action, **details)
    }
    class BorrowingRecord {
        +start_loan(book_id, due)
        +end_loan(book_id) datetime
        +extend_loan(book_id, due)
    }
    class Book {
        +total_books_created: int
        +available_copies: int
        +borrow()
        +return_copy()
    }
    class ISBN {
        <<value object>>
        +digits: str
        +is_valid(str)$ bool
    }
    class Money {
        <<value object>>
        +amount: Decimal
        +__add__() Money
    }
    class Transaction {
        <<abstract>>
        #_status: TransactionStatus
        +execute(Book, Member)*
    }
    class IssueTransaction {
        +period: DateRange
        +is_overdue(now) bool
    }
    class ReturnTransaction {
        +fine: Money
    }
    class RenewTransaction
    class ReservationTransaction
    class DateRange {
        <<value object>>
    }
    class FinePolicy {
        -__daily_rate: Money
        +for_days(int) Money
    }
    class Library {
        +__len__() int
        +__contains__() bool
        +search(query) Book[]
    }

    Identifiable <|-- Entity
    Entity <|-- User
    Entity <|-- Book
    Entity <|-- Transaction
    User <|-- Member
    User <|-- Staff
    Staff <|-- Librarian
    ReportingMixin <|-- Librarian
    AuditableMixin <|-- Librarian
    Librarian <|-- HeadLibrarian
    Transaction <|-- IssueTransaction
    Transaction <|-- ReturnTransaction
    Transaction <|-- RenewTransaction
    Transaction <|-- ReservationTransaction

    Member *-- BorrowingRecord : composes
    Member *-- Money : composes (balance)
    Book *-- ISBN : composes
    IssueTransaction *-- DateRange : composes
    AuditableMixin *-- AuditLog : composes
    ReturnTransaction *-- Money : composes (fine)
    Library o-- Book : aggregates
    Library o-- Member : aggregates
    FinePolicy *-- Money : composes
```

Filled diamonds (`*--`) are composition: the part is created by the whole and
dies with it. Hollow diamonds (`o--`) are aggregation: the parts exist
independently.

## Modules and packages

**Module** = one `.py` file. **Package** = a directory with `__init__.py`.
`smartlms.services.search` is a package; `smartlms.services.search.title` is a
module inside it.

### What `__init__.py` is for here

Two jobs, no more:

1. **Marking the directory as a package** and giving it a docstring that says
   what the layer is responsible for.
2. **Curating the public API** with an explicit `__all__`, so
   `from smartlms.domain import Member` works while `smartlms.domain.base` stays
   an implementation detail. `__all__` also controls `from x import *` and tells
   readers which names are supported.

What they deliberately do *not* do: run work at import time. Importing
`smartlms` opens no database and configures no logging — that only happens when
an entry point asks for it.

### Absolute imports, and why

Every import in `src/` is absolute:

```python
from smartlms.domain.book import Book          # yes
from ..domain.book import Book                 # no
```

* You can read any import and know exactly where the name lives, without
  counting dots or knowing your own depth.
* Moving a module does not silently change what its relative imports resolve to.
* Copying a snippet into a REPL or another module works unchanged.

The cost — longer lines — is trivial next to a mis-resolved relative import.

### Private components

* `smartlms/_internal/` — package-private helpers (`passwords`, `ids`). The
  underscore says "not public API, no compatibility promise". Nothing outside
  `smartlms` should import it, and star-imports skip it.
* `_leading_underscore` functions and attributes are internal to their module or
  class. `__double_underscore` attributes are name-mangled for invariant-critical
  state (see [CONCEPTS.md §4](CONCEPTS.md#4-encapsulation--public-protected-private)).

Python enforces none of this; it is a convention that tools and humans respect.

### How the layering prevents circular imports

A cycle needs an arrow pointing back up. The rule forbids that, so cycles cannot
form:

* `domain` imports nothing from the project except `domain` and `_internal`, so
  it can never participate in a cycle.
* `services` may import `domain` and the repository **ports**, but never an
  adapter, and never an interface.
* Where two collaborators need each other, the shared abstraction goes
  *downward*: `InventoryService` pushes messages through the
  `SupportsNotification` **protocol declared in `domain`**, and
  `NotificationService` reads loans through `InventoryService`. Neither imports
  the other's module for the push direction, so no cycle.

The old tree had no cycles either, but it had eight function-level imports
placed defensively against them, plus a UI module that constructed the database
and a Flask app that imported the desktop entry point. Those are the couplings
this layout removes.

## Request lifecycle (web)

```
browser → Flask route (interfaces/web/views/*)
        → decorator: login_required / member_required / librarian_required
        → before_request: CSRF check
        → app.<service>.<operation>()          ← the only line with logic in it
              → domain objects enforce the rules, raising SmartLMSError
              → UnitOfWork commits, or rolls everything back
        ← flash(message) / render_template(...)
```

A view never checks availability, computes a fine or formats a due date from
raw parts. If a rule needs changing, there is exactly one place to change it,
and a test that fails when it moves.

## Storage

SQLite, schema version 2, migrations in
[`persistence/sqlite/database.py`](../src/smartlms/persistence/sqlite/database.py).

| Table | Notes |
|---|---|
| `users` | core columns + a JSON `data` column for role-specific fields |
| `books` | one row per title, `isbn` UNIQUE |
| `transactions` | one row per event, subclass fields in a JSON `payload` |
| `requests` | member requests and their outcome |
| `notifications` | durable; previously an in-memory list that every restart lost |
| `schema_version` | single row, drives the migration path |

A pre-refactor database is upgraded in place on first open: `password` →
`password_hash`, member `borrowed_books` → `current_loans` with due dates
recovered from open issue transactions, `transactions.data` → `payload`.
Old unsalted hashes keep working and are re-hashed to PBKDF2 on the owner's
next login. Covered by `test_legacy_database_is_migrated_in_place`.

Every statement is parameterised; `test_sql_is_always_parameterised` fails CI if
an f-string ever appears near SQL.
