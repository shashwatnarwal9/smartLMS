# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/).

## [2.0.0] — 2026-07-28

A full restructure: same product, rebuilt as a layered, tested package. Every
removal below is recoverable from git history (tag `pre-oop-refactor`).

### Added

- **`src/` layout** with four layers — `domain`, `services`, `persistence`,
  `interfaces` — grouped by functionality, plus `app.py` as the composition root.
- **Value objects**: `Money` (Decimal, operator overloading), `ISBN` (checksum
  validated), `DateRange`, all with `__slots__`.
- **Exception hierarchy** rooted at `SmartLMSError`, each carrying structured
  context (`book_id`, `member_id`, `limit`, …) instead of a bare message.
- **Repository ports** (`persistence/repository.py`) with SQLite and in-memory
  adapters, and a `UnitOfWork` so multi-step operations commit atomically.
- **Injectable `Clock`** (`SystemClock`, `FixedClock`) — no `datetime.now()` in
  domain code, so overdue and fine logic is testable.
- **Renewals and reservations**, end to end: `RenewTransaction` (capped at two,
  refused when overdue) and `ReservationTransaction` (only when no copies are
  free, notifies the first in the queue when one returns).
- **Head librarian role** with fine-waiver authority above a librarian's limit.
- **Search strategies** as one class per module, swappable at runtime.
- **Recommendation strategies**: genre, popularity, recent, collaborative,
  hybrid, plus an optional PyTorch `neural` strategy behind `pip install -e ".[ml]"`.
- **Durable notifications** in their own table.
- **Reports built from `ReportSection` objects**, iterated polymorphically.
- **CSRF protection** on every state-changing route, session hardening
  (`HttpOnly`, `SameSite`, configurable `Secure`, expiry) and login/role
  decorators.
- **Forced password change** support, used by `seed --random-passwords` and by
  `scripts/migrate_passwords.py --reset-legacy`.
- **`smartlms` CLI** (`web`, `desktop`, `seed`, `inspect`) and a `python -m smartlms`
  entry point.
- **Scripts**: `seed.py`, `migrate_passwords.py`, `query_db.py`, `smoke_test.py`.
- **Test suite**: 240+ tests, 91% coverage, including OOP-behaviour tests, a
  layering contract test, and a legacy-database migration test.
- **Tooling**: `pyproject.toml` (PEP 621, extras `web`/`dev`/`ml`), ruff, mypy
  strict, pytest with an 80% coverage gate, pre-commit, GitHub Actions CI across
  Python 3.10/3.11/3.12.
- **Documentation**: `ARCHITECTURE.md`, `CONCEPTS.md`, `MRO.md`, `DECISIONS.md`,
  `AUDIT.md`, `CONTRIBUTING.md`, `LICENSE`, `.env.example`.

### Changed

- **Passwords** are salted PBKDF2-HMAC-SHA256 (240k iterations) verified in
  constant time, replacing unsalted single-round SHA-256. Existing hashes keep
  working and are upgraded on next login.
- **Configuration** comes from `SMARTLMS_*` environment variables; the fine rate,
  cap, loan length, borrowing limit, database path, upload directory and Flask
  secret key are no longer literals in the code.
- **Flask app** is built by a factory instead of eleven module-level singletons
  created at import time.
- **Desktop UI** is ~500 lines of thin views over the services, replacing a
  1,856-line `UIManager` that opened its own database connection.
- **Transaction ids** are UUID-based. The old
  `TYPE_YYYYMMDDHHMMSS_userid` scheme was a PRIMARY KEY written with
  `INSERT OR REPLACE`: two issues to one member in the same second silently
  overwrote each other.
- **Foreign keys are enforced** (`PRAGMA foreign_keys = ON`); they were declared
  but never switched on. Deleting a title with circulation history now raises a
  readable error instead of orphaning rows.
- **Errors** are raised, not returned as `None`/`False`. A missing book, an
  unavailable book and a storage failure are now distinguishable by type.
- **Logging** is configured in one place; the persistence layer no longer prints.
- **README** rewritten to describe what the code does — the Singleton, Observer
  and Factory pattern claims, the "AI-based" description of a sort-by-count
  heuristic, and the "17 classes" count are gone.

### Fixed

- `BorrowingRecord` defines `__len__`, so `record or BorrowingRecord()` in
  `Member.__init__` discarded a member's borrowing history whenever they had no
  books out. Same latent bug fixed for `Money` and `AuditLog`.
- Fines are computed against the actual return moment; the old code used
  `datetime.now()` in the calculator while the transaction stored its own
  timestamp — two clocks for one event.
- Recommendations no longer suggest books the member has already read.
- Notifications survive a restart and are shared between the web and desktop
  apps (they were a per-process list).
- `available_copies` can no longer be set out of range through any path.

### Security

- **Removed `GET /init-data`**, which deleted the database with no
  authentication and could be triggered by an `<img>` tag.
- **Seeded demo accounts use the account name as the password** (`admin` /
  `admin`) for coursework convenience, with `--random-passwords` for anything
  networked. Unlike the old `admin123`, these are hashed with salted PBKDF2,
  exist only in sample data, are not printed on the login page, and cannot be
  produced through registration or password change, which still validate.
- **Removed the hardcoded Flask secret key** (`smartlms_secret_key_2024`), which
  allowed anyone with the repository to forge an admin session. A key now comes
  from the environment, or is random per start.
- **Added the missing authorisation check on PDF download** — the route had none,
  so any anonymous visitor could enumerate ids and take every uploaded file. It
  now requires a login and refuses paths outside the upload directory.
- **CSRF tokens** on all state-changing routes.
- **Login no longer reveals whether a user id exists**, no longer advertises
  `admin/admin123` and `member1/pass123`, and no longer logs password hash
  prefixes.
- `debug=True` is off by default and driven by `SMARTLMS_DEBUG`.
- Exception text is no longer rendered to the browser.
- Registration validates ids, emails and password length.
- `uploads/` is gitignored (uploaded PDFs would previously have been committed).

### Removed

| Removed | Reason |
|---|---|
| `models/`, `utils/`, `managers/`, `ui/` | Replaced by `src/smartlms/{domain,services,persistence,interfaces}` |
| `utils/theme_manager.py` | Presentation logic in the utility layer that rewrote the whole user record to store one string; the palettes now live in `interfaces/web/theme.py` and the preference is an attribute on `User` |
| `utils/logger.py` | Re-implemented `logging.getLogger`; replaced by `logging_setup.py` |
| `query_db.py` (repo root) | Moved to `scripts/query_db.py` and rewritten to use the repositories |
| `requirements.txt`, `requirements_web.txt` | Superseded by `pyproject.toml` extras; one of them claimed "no external dependencies" and then required Flask |
| `FEATURES_ADDED.md`, `PROJECT_SUMMARY.md`, `QUICK_START.md` | Three overlapping status documents; the accurate parts are in README and this changelog. QUICK_START also published the default credentials |
| `docs/CLASS_DESCRIPTIONS.md`, `docs/FLOW_OF_EXECUTION.md`, `docs/UML_DIAGRAMS.md` | Described the old structure; replaced by `docs/ARCHITECTURE.md` and `docs/CONCEPTS.md` |
| `ThemeManager.apply_theme_to_widget` | An empty method whose body was `pass` |
| `SearchEngine.update_books`, `get_popular_books`, `get_recent_books` | No callers; the new engine covers the same ground |
| `NotificationManager.mark_as_read`, `clear_notifications` | Unreachable from either UI; equivalents exist on `NotificationService` and are wired up |
| `User.verify_password` (old form) | Compared hashes with `==`; replaced by a constant-time implementation |

## [1.0.0] — 2025-11-26

Initial version: Tkinter desktop app and Flask web app over a shared SQLite
database, with issue/return, fines, requests, heuristic recommendations,
reports, badges and theming.
