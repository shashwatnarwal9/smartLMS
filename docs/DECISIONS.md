# Decision log

Judgement calls made during the autonomous refactor, in the format
*Context → Decision → Consequences → Alternatives rejected*. Newest last.

---

## ADR-001 · Layer by functionality, not by type

**Context.** The old tree grouped code as `models/`, `utils/`, `managers/`,
`ui/`. `utils/` ended up holding a SQLite adapter, an auth service, a domain
policy (fine calculation) and a UI theme palette — four different reasons to
change in one directory.

**Decision.** `src/smartlms/{domain,services,persistence,interfaces}` with a
one-way dependency rule, enforced by a test that walks the AST of every module.

**Consequences.** Persistence can be swapped without touching services; tests
run against an in-memory adapter; a new front end is a new folder under
`interfaces/`. The cost is more files and a longer import line.

**Alternatives rejected.** Keeping the flat layout and adding docstrings — it
was the *grouping* that produced the coupling, not the naming.

## ADR-002 · Enforce layering with a test, not `import-linter`

**Context.** The brief asked for an `import-linter` contract **or** a test.

**Decision.** [`tests/test_architecture.py`](../tests/test_architecture.py) —
~15 lines of `ast` parsing that also checks for bare `except`, `print()` in
library code, and f-string SQL.

**Consequences.** One fewer dependency and config file; failures name the file
and the offending import. If the rules grow much more complex, `import-linter`
becomes the better tool.

**Alternatives rejected.** `import-linter` — a dependency plus a `.ini` contract
to enforce a rule one test already covers.

## ADR-003 · PBKDF2-HMAC-SHA256 from the standard library, not bcrypt

**Context.** Passwords were stored as unsalted single-round SHA-256 (the audit
found the "plaintext" suspicion was wrong but the reality was not much better).
The brief allowed bcrypt or `hashlib.pbkdf2_hmac`.

**Decision.** PBKDF2-HMAC-SHA256, 240,000 iterations, 16-byte random salt,
encoded as `pbkdf2_sha256$iterations$salt$hash`, verified with
`hmac.compare_digest`.

**Consequences.** The base install stays dependency-free (`pip install smartlms`
pulls nothing), and the work factor is tunable per hash because it is stored in
the string. bcrypt/argon2 would resist GPU attack slightly better.

**Alternatives rejected.** bcrypt (a compiled third-party dependency for a
student project that must run anywhere); leaving SHA-256 (indefensible).

## ADR-004 · Legacy hashes are upgraded on login, not invalidated

**Context.** Existing databases hold unsalted SHA-256 hashes. Forcing a reset
locks everyone out; keeping them is insecure.

**Decision.** `verify_password` recognises the legacy format, and `AuthService`
re-hashes with PBKDF2 on the first successful login. `scripts/migrate_passwords.py
--reset-legacy` is available when the old passwords may have leaked — which is
true for any account still using the published `admin123` / `pass123`.

**Consequences.** Nobody is locked out, and the population self-heals as people
log in. Accounts that never log in keep a weak hash until an administrator runs
the script.

**Alternatives rejected.** Invalidate everything (hostile); keep dual formats
forever (never converges).

## ADR-005 · Random seeded passwords with a forced change

**Context.** `admin/admin123` and `member1/pass123` appeared in the README, the
login page, the console banner, the source and the git history.

**Decision (revised — see ADR-016).** `seed()` originally generated a random
password per account, printed it once, and forced a change at first login. That
behaviour is now behind `--random-passwords`; the default is the account name.

**Consequences.** Nothing is *shipped* with a working default: the credentials
only exist once someone runs `seed` on their own database.

**Alternatives rejected.** Keeping `admin123` in the README, login page, banner
and source, which is what made the old version trivially exploitable.

## ADR-016 · Demo credentials: password = account name

**Context.** ADR-005's random passwords are correct for a deployment and
friction for the thing this repository is mostly used for: a demo or a viva,
where "log in as the librarian" should not start with a password hunt. The
owner asked for `admin` / `admin`.

**Decision.** Seeded accounts get the account name as their password, with no
forced change. `--random-passwords` restores ADR-005 behaviour. The strength
rules are untouched for every other path — `User.password` still rejects
anything under six characters, so `admin` cannot be set through registration or
password change. The seed reaches a deliberately-named
`User.set_password_unchecked`, documented as seeding-only.

**Consequences.** A demo instance has guessable credentials — that is the
explicit request, and the README, the CLI output and the seed module all say so
and give the one command that fixes it. The distinction from the old code is
real: those credentials were *published* and applied to every deployment;
these appear only in sample data, are still salted PBKDF2 in the database, and
are never rendered on a page.

**Alternatives rejected.** Lowering the global minimum password length to four
(weakens a real rule for every user, to save the fixture one method call);
renaming the accounts to six-plus characters (`administrator`) so the normal
setter would accept them — more typing at exactly the moment the request was
about less.

## ADR-006 · CSRF protection hand-rolled, not Flask-WTF

**Context.** Every state-changing route was an unprotected cookie-authenticated
POST. Flask-WTF is the usual answer but brings WTForms and a form-object
rewrite of every template.

**Decision.** A ~40-line `before_request` check
([`interfaces/web/security.py`](../src/smartlms/interfaces/web/security.py)):
a per-session token, compared with `hmac.compare_digest`, required on every
non-safe method. Templates include one hidden field.

**Consequences.** Protection is opt-out rather than opt-in — a new POST route is
covered the moment it is written — with no new dependency. It does not give the
field validation and CSRF-per-form that Flask-WTF would.

**Alternatives rejected.** Flask-WTF (rewrites every template for one feature);
`SameSite=Strict` alone (not a substitute).

## ADR-007 · Books with circulation history cannot be deleted

**Context.** The old code deleted books freely; the new schema enables
`PRAGMA foreign_keys`, so a delete with transactions attached fails at the
driver level.

**Decision.** `InventoryService.delete_book` checks first and raises
`InvalidStateError` with a readable message; the UI shows it as a flash.

**Consequences.** History is never orphaned, and librarians get an explanation
instead of a 500. Removing a title that has ever been lent needs a future
"archive" flag.

**Alternatives rejected.** `ON DELETE CASCADE` (destroys the audit trail);
disabling foreign keys (the old behaviour, which is how orphans appeared).

## ADR-008 · `TypeVar` instead of `typing.Self`

**Context.** The brief listed `Self` as permitted 3.10+ syntax. It is actually
Python 3.11+, and CI runs 3.10.

**Decision.** Alternative constructors use a bound `TypeVar`
(`BookT = TypeVar("BookT", bound="Book")`), the pre-3.11 spelling with identical
subclass-aware typing.

**Consequences.** Works on 3.10; slightly noisier signatures. When 3.10 support
is dropped, a mechanical find-and-replace restores `Self`.

**Alternatives rejected.** `typing_extensions` (a dependency for syntax sugar);
raising the floor to 3.11 (contradicts the required CI matrix).

## ADR-009 · `_internal/` holds real helpers, or it would not exist

**Context.** The brief's tree includes `_internal/` to demonstrate the
private-component convention. An empty package created to illustrate a naming
rule is scaffolding.

**Decision.** `_internal/` contains `passwords.py` and `ids.py` — stdlib-only,
side-effect-free helpers genuinely used by both the domain and the scripts, and
belonging to no single layer.

**Consequences.** The convention is demonstrated by something load-bearing.

**Alternatives rejected.** An empty `_internal/` with a docstring; putting
password hashing in `domain/` (it is a cross-cutting mechanism, not a business
concept).

## ADR-010 · Four transaction types, all reachable from the UI

**Context.** The brief asks for `Issue`, `Return`, `Renew` and `Reservation`.
The audit criticised the old `execute()` methods for being fake polymorphism, so
adding two classes nothing calls would repeat that mistake.

**Decision.** All four implement real, distinct behaviour, and **renew** and
**reserve** are wired end to end — web buttons, desktop buttons, service methods,
tests. Renewals are capped at two per loan and refused when overdue;
reservations are refused when copies are available, and the first person in the
queue is notified when a copy comes back.

**Consequences.** Two genuine features, more surface to maintain.

**Alternatives rejected.** Classes with no callers, or dropping the two types.

## ADR-011 · Notifications are persisted, not held in a list

**Context.** `NotificationManager` kept notifications in `self._notifications`,
so every restart lost them and the desktop and web apps each had their own set.

**Decision.** A `notifications` table plus a repository port. Time-sensitive
notices (overdue, due-soon) are **derived** on read instead of stored, so they
cannot go stale.

**Consequences.** Notifications survive restarts and are shared between front
ends; a returned book stops being "overdue" immediately.

**Alternatives rejected.** Storing derived notices (goes stale); keeping the
in-memory list (the bug).

## ADR-012 · Money is `Decimal` with explicit `ROUND_HALF_UP`

**Context.** Fines were `float`. `0.1 + 0.2` is not `0.3`, and money should not
be binary floating point.

**Decision.** A `Money` value object wrapping `Decimal`, quantised to cents with
an explicit `ROUND_HALF_UP`.

**Consequences.** Exact arithmetic and a distinct type, so `Money + int` raises
instead of silently working. Decimal's default is banker's rounding, which
surprises people reading $2.345 as $2.34 — hence the explicit mode.

**Alternatives rejected.** Integer cents (readable output needs conversion
everywhere); floats (the problem).

## ADR-013 · Templates rewritten rather than patched

**Context.** The sixteen templates were built around the old dict shapes
(`stats.total_books_issued`, `notif.timestamp[:16]`, `"%.2f"|format(fine)`), and
several embedded logic or leaked credentials.

**Decision.** Rewrite them against the new view models, keeping the existing
class names so `style.css` (2,590 lines) still applies unchanged.

**Consequences.** The look is preserved, the markup is smaller and every form
carries a CSRF token. Some decorative markup (animated counters, progress rings)
was dropped where it displayed invented numbers such as a "reading streak" that
was really the on-time-return count.

**Alternatives rejected.** Mechanical find-and-replace (would have preserved the
dict-shaped view models the refactor exists to remove).

## ADR-014 · Desktop UI rebuilt as tabs, not screen-swapping

**Context.** `UIManager` was 1,856 lines: 36 methods, 17 nested closures, and a
hand-rolled screen manager that destroyed and rebuilt widgets on every
navigation.

**Decision.** A `ttk.Notebook` per role, one `refresh()` per screen, and a shared
`run_action` helper that turns any `SmartLMSError` into a message box.

**Consequences.** ~500 lines instead of 1,856, no duplicated
"destroy-all-children-except-nav" block, and no business logic in callbacks. The
layout is plainer than the hand-built one.

**Alternatives rejected.** Porting the old screen manager as-is.

## ADR-015 · Torch stays optional, and the README says what it really is

**Context.** The old README claimed "AI-Based Recommendations" for code that
sorted by borrow count. The brief asks for a real PyTorch recommender.

**Decision.** `services/recommendations/neural.py` implements a genuine
`nn.Module` matrix-factorisation recommender behind the `[ml]` extra, importable
without torch (`TORCH_AVAILABLE` flag), with tests that skip when torch is
absent. The docs state plainly that on a catalogue this size the heuristics are
what the app actually uses.

**Consequences.** The lecture material is demonstrated on real project data
without inflating the install or the claims.

**Alternatives rejected.** Torch as a base dependency (a 2 GB wheel for a
library manager); dropping it (the brief asks for it); calling it "AI-powered"
(the claim the audit flagged).

---

## Compromises

* **`ruff` docstring rules (D102) on trivial accessors.** The brief asks for
  docstrings on every public method; ruff counts each `@property` getter as one.
  Rather than silence the rule, ~260 one-line docstrings were generated for
  accessors. Some read as boilerplate ("The book id."); the alternative was
  disabling a rule that catches genuinely undocumented methods.
* **`PADDING: dict[str, Any]` in the desktop widgets.** tkinter's stubs declare
  explicit keyword parameters, so unpacking a `dict[str, int]` into `.pack()` is
  a mypy error even though it is correct at runtime. Typing the constant as
  `Any` is a targeted concession; the alternative was repeating
  `padx=8, pady=4` at ~50 call sites or excluding the package from type checking.
* **`Money` assignment raises `TypeError`, not `FrozenInstanceError`.** A CPython
  quirk in frozen+slots dataclasses (the generated `__setattr__` closes over the
  pre-slots class). Assignment is still refused; the test accepts either
  exception and says why.

## Known gaps

* **No payment ledger.** `pay_fine` reduces the balance but does not record a
  payment transaction, so "who paid what, when" is not answerable. It is a
  feature, not a refactor — see [CONCEPTS.md §11](CONCEPTS.md#11-what-i-deliberately-did-not-do).
* **Reservations do not expire.** A reservation stays outstanding until a copy
  comes back. A real library would expire them after a few days.
* **Desktop coverage is excluded from the coverage gate.** Tkinter screens are
  exercised by `scripts/smoke_test.py` (they build, render a frame and close),
  not by unit tests; driving widget callbacks headlessly would need a UI test
  harness that costs more than it would catch here.
* **Torch was not installed in this environment**, so the four `@pytest.mark.torch`
  tests are skipped rather than green. They run under `pip install -e ".[ml]"`.
