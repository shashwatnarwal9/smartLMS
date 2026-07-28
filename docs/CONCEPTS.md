# OOP concepts, and where they live

Every concept from the coursework, mapped to real code with a line number and
a one-line justification. Anything deliberately **not** implemented is listed
honestly in [§11](#11-what-i-deliberately-did-not-do).

Line numbers refer to the tree at the tip of `refactor/oop-alignment`.

---

## 1. Classes, objects, `self`, `__init__`

| Concept | Where | Why it fits here |
|---|---|---|
| Class with validating `__init__` | [`domain/book.py:116`](../src/smartlms/domain/book.py#L116) | A `Book` with a blank title or negative copies is not a book; the constructor is the only place that can guarantee it never exists |
| Validating `__init__` on users | [`domain/user.py:106`](../src/smartlms/domain/user.py#L106) | Name and email go through their setters, so one rule covers construction and later edits |
| `__repr__` (unambiguous, dev-facing) | [`domain/book.py:371`](../src/smartlms/domain/book.py#L371), [`domain/base.py:49`](../src/smartlms/domain/base.py#L49) | `Book(book_id='B001', title='1984', isbn='9780451524935', 1/2 available)` tells a debugger everything; `str()` would not |
| `__str__` (human-facing) | [`domain/book.py:367`](../src/smartlms/domain/book.py#L367), [`domain/user.py:287`](../src/smartlms/domain/user.py#L287) | `1984 by George Orwell` is what a template prints |
| **Class variable** vs instance variable | [`domain/user.py:310`](../src/smartlms/domain/user.py#L310) (`Member.MAX_BOOKS_ALLOWED`), [`domain/book.py:135`](../src/smartlms/domain/book.py#L135) (`Book.total_books_created`) | The borrowing limit is *library policy*: changing it must change the rule for every member at once. `total_books_created` answers a question about the class, not an instance |
| Class variable driven by configuration | [`app.py:35`](../src/smartlms/app.py#L35) | `apply_domain_policies` writes the configured limit onto the class at start-up — one assignment, whole-system effect |
| `__slots__` | [`domain/fine.py:27`](../src/smartlms/domain/fine.py#L27) (`Money`), [`domain/book.py:55`](../src/smartlms/domain/book.py#L55) (`ISBN`), [`domain/transaction.py:48`](../src/smartlms/domain/transaction.py#L48) (`DateRange`) | Hot, tiny, immutable value objects created in bulk (one `Money` per fine, per report row). Dropping the per-instance `__dict__` is a real memory saving; the cost — no ad-hoc attributes — is exactly the guarantee a value object wants. Proven by `test_value_objects_use_slots` |

**`self`**: every method takes it explicitly because Python passes the instance
rather than hiding it — `member.apply_fine(x)` is `Member.apply_fine(member, x)`.
That is why an unbound `Member.apply_fine(Money.of(5))` fails: no instance.

## 2. Class methods, static methods, and the difference

| Kind | Example | Why that kind |
|---|---|---|
| `@classmethod` alternative constructor | [`Book.from_row`](../src/smartlms/domain/book.py#L186), [`Member.from_row`](../src/smartlms/domain/user.py#L346), [`Librarian.from_row`](../src/smartlms/domain/user.py#L632), [`BookRequest.from_row`](../src/smartlms/domain/request.py#L143) | Needs the *class* to build an instance of the right subclass, not an existing instance. `Member.from_row` is the fix for the audit's worst finding: the same "construct, then poke protected attributes" block was copy-pasted in six modules |
| `@classmethod` factory with computation | [`IssueTransaction.create`](../src/smartlms/domain/transaction.py#L279), [`ReturnTransaction.create`](../src/smartlms/domain/transaction.py#L411), [`RenewTransaction.create`](../src/smartlms/domain/transaction.py#L513) | Callers say "issue this for 14 days"; the class works out dates and fines, so no caller hand-rolls `now + timedelta(...)` |
| `@classmethod` registry dispatch | [`Transaction.from_row`](../src/smartlms/domain/transaction.py#L207) with [`__init_subclass__`](../src/smartlms/domain/transaction.py#L99) | Rebuilds the right subclass from a row without an `if/elif` ladder — a fifth transaction type needs no edit here |
| `@classmethod` alternative constructors on the façade | [`SmartLMS.from_settings` / `.in_memory`](../src/smartlms/app.py#L46) | Same object, two wirings: SQLite for production, dictionaries for tests |
| `@staticmethod` | [`ISBN.is_valid`](../src/smartlms/domain/book.py#L83), [`ISBN.normalise`](../src/smartlms/domain/book.py#L78) | Answers a question about a *string*. It must be callable before an instance exists — `__post_init__` uses it to decide whether the instance may exist at all |
| `@staticmethod` helper | [`Transaction._parse`](../src/smartlms/domain/transaction.py#L199), [`AuthService._clean_id`](../src/smartlms/services/auth.py#L146) | Pure functions that belong to the class by topic, not by state |

**The three method types, in this project's own terms**

```python
book.borrow()  # instance method: needs THIS book's copy count
Book.from_row(row)  # classmethod:    needs the class, to build an instance
ISBN.is_valid("978...")  # staticmethod:   needs neither; grouped here for cohesion
```

## 3. Inheritance — all four forms

```
Entity (ABC)
 └── User (ABC)                                    role is an abstract property
      ├── Member                                   SINGLE
      └── Staff                                    MULTILEVEL: User → Staff →
           └── Librarian(Staff, ReportingMixin,    MULTIPLE (mix-ins)
                         AuditableMixin)
                └── HeadLibrarian                  MULTILEVEL, level 4

Transaction (ABC)                                  HIERARCHICAL
 ├── IssueTransaction   ├── ReturnTransaction
 ├── RenewTransaction   └── ReservationTransaction
```

| Form | Where | Why it is the right relationship |
|---|---|---|
| Single | [`Member(User)`](../src/smartlms/domain/user.py#L296) | A member IS-A user with borrowing behaviour |
| Multilevel | [`Staff(User)`](../src/smartlms/domain/user.py#L546) → [`Librarian`](../src/smartlms/domain/user.py#L596) → [`HeadLibrarian`](../src/smartlms/domain/user.py#L673) | `Staff` exists because employee id and department are common to every staff role and meaningless for members. `HeadLibrarian` earns its level with real authority: [`approve_waiver`](../src/smartlms/domain/user.py#L689) clears fines a plain librarian must escalate |
| Hierarchical | [`transaction.py:251/381/483/568`](../src/smartlms/domain/transaction.py#L251) | Four things that happen to a book, sharing identity, status and serialisation, differing in `execute()` |
| Multiple (mix-ins) | [`Librarian(Staff, ReportingMixin, AuditableMixin)`](../src/smartlms/domain/user.py#L596) | Reporting and auditing are capabilities, not identities. A mix-in adds one behaviour and stays out of the type hierarchy's meaning |
| `super().__init__()` everywhere | [`user.py:134`](../src/smartlms/domain/user.py#L134), [`book.py:154`](../src/smartlms/domain/book.py#L154), [`transaction.py:114`](../src/smartlms/domain/transaction.py#L114) | See below |
| Cooperative `**kwargs` | every `__init__` in the chain, e.g. [`Entity`](../src/smartlms/domain/base.py#L35), [`ReportingMixin`](../src/smartlms/domain/user.py#L474) | Lets `Librarian` mix three bases without any class knowing the full chain |

**Why `super()` and never `Parent.__init__(self, ...)`**

`super()` follows the MRO; an explicit parent call jumps straight to that one
class. In `Librarian`, `Staff.__init__(self, ...)` would run `Staff` → `User` →
`Entity` and then stop — `ReportingMixin` and `AuditableMixin` would never
initialise, so `librarian.audit_log` would not exist and the first audit call
would raise `AttributeError`. One `super().__init__(**kwargs)` reaches all five.
Walked step by step in [MRO.md](MRO.md); asserted by
`test_librarian_mro_is_exactly_this` and `test_cooperative_init_runs_every_class_once`.

The old code already used `super()` correctly, so there was nothing to convert —
the audit says so rather than inventing a conversion.

**PyTorch is the same lesson in the wild**:
[`TorchEmbeddingRecommender(RecommendationStrategy, nn.Module)`](../src/smartlms/services/recommendations/neural.py#L56)
must call `super().__init__()` or `nn.Module`'s parameter registry never
initialises and the optimizer silently trains nothing.

## 4. Encapsulation — public, protected, private

| Level | Example | Notes |
|---|---|---|
| **Public** | `book.title`, `member.name` | Read freely; `name` and `email` validate on write ([`user.py:177`](../src/smartlms/domain/user.py#L177)) |
| **Protected** `_single` | `User._password_hash`, `Transaction._status`, `Member._record` | Subclass-visible internals. A *convention*: Python signals, it does not bar the door. `test_protected_attributes_are_visible_to_subclasses` shows outside code can still reach them |
| **Private** `__double` | [`Member.__fine_balance`](../src/smartlms/domain/user.py#L335), [`FinePolicy.__daily_rate` / `__max_fine`](../src/smartlms/domain/fine.py#L117) | Invariant-critical state. Python mangles the name to `_Member__fine_balance`, so a subclass defining its own `__fine_balance` cannot collide with or corrupt this one — that is what mangling is *for*. It is **not** a security barrier: `test_name_mangling_is_a_convention_not_a_lock` reaches the value from outside and proves the subclass shadowing case |

**Java/C++ `protected` vs Python's convention.** In Java the compiler refuses
access outside the class and its subclasses: the guarantee is enforced. Python
has no access control at all — `_x` is a note to the reader ("internal, may
change") and `__x` is a *name transformation* that prevents accidental
collisions, not deliberate access. The practical difference: in Java you design
for a compiler; in Python you design for a colleague, and you make the right
thing easy (`apply_fine`) rather than making the wrong thing impossible.

**Properties that validate** (all naive `get_x`/`set_x` pairs are gone):

| Property | Rule | Where |
|---|---|---|
| `Book.available_copies` | rejects negatives and values above `total_copies`, raising `InvalidStateError` | [`book.py:306`](../src/smartlms/domain/book.py#L306) |
| `Book.rating` | 0–5 only | [`book.py:294`](../src/smartlms/domain/book.py#L294) |
| `Member.fine_balance` | **read-only** — no setter; moves only through [`apply_fine`](../src/smartlms/domain/user.py#L425) / [`pay_fine`](../src/smartlms/domain/user.py#L431), which keep it non-negative | [`user.py:421`](../src/smartlms/domain/user.py#L421) |
| `User.password` | **write-only** — assigning hashes with PBKDF2, reading raises `AttributeError`; length rules enforced here (the seed fixture uses a separate, documented `set_password_unchecked`) | [`user.py:228`](../src/smartlms/domain/user.py#L228) |
| `User.email` / `name` / `theme_preference` | format and length rules | [`user.py:177`](../src/smartlms/domain/user.py#L177) |
| `Member.membership_type` | closed set | [`user.py:388`](../src/smartlms/domain/user.py#L388) |

## 5. Abstraction

| Concept | Where | Why |
|---|---|---|
| `abc.ABC` + `@abstractmethod` | [`User`](../src/smartlms/domain/user.py#L106), [`Transaction`](../src/smartlms/domain/transaction.py#L88), [`Repository`](../src/smartlms/persistence/repository.py#L25), [`RecommendationStrategy`](../src/smartlms/services/recommendations/base.py#L11), [`SearchStrategy`](../src/smartlms/services/search/base.py#L10), [`ReportSection`](../src/smartlms/services/reporting.py#L71) | Each defines a contract with no sensible default implementation |
| Instantiation refused | `test_abstract_classes_cannot_be_instantiated` | `User()` raises `TypeError`, proving the ABC does its job |
| `@property` + `@abstractmethod` | [`User.role`](../src/smartlms/domain/user.py#L160), [`Identifiable.id`](../src/smartlms/domain/base.py#L21), [`ReportSection.heading`](../src/smartlms/services/reporting.py#L80) | Callers read `user.role` like an attribute; subclasses cannot forget it |
| `typing.Protocol` | [`SupportsNotification`](../src/smartlms/domain/protocols.py#L19), [`SupportsSearch`](../src/smartlms/domain/protocols.py#L31), [`Clock`](../src/smartlms/domain/clock.py#L19) | See below |

**Protocol or ABC?** Use an **ABC** when you own every implementation and want
shared behaviour plus a hard failure on a missing method (`Repository`,
`Transaction`). Use a **Protocol** when the implementer should not have to
inherit from you: `NotificationService` satisfies `SupportsNotification` by
having a `notify` method, so `InventoryService` can push messages without the
two services importing each other. It also lets the domain declare what it
needs (`SupportsSearch`) while the implementation lives in an outer layer —
declaring the port as an ABC would force `services` to inherit from `domain`
classes, which is a heavier coupling than the rule requires.

## 6. Polymorphism

| Kind | Where | Notes |
|---|---|---|
| Runtime/subtype | [`Transaction.execute`](../src/smartlms/domain/transaction.py#L177) over Issue/Return/Renew/Reservation | `for txn in transactions: txn.execute(book, member)` — genuinely different behaviour each time. In the old code both `execute()` methods just set `status = "Completed"`: polymorphism in name only |
| Heterogeneous iteration | [`ReportGenerator.generate`](../src/smartlms/services/reporting.py#L342) over `ReportSection`s | One loop, five concrete section types, no `isinstance` |
| Duck typing | [`SearchEngine.search`](../src/smartlms/services/search/engine.py#L18), [`RecommendationEngine`](../src/smartlms/services/recommendations/engine.py#L22) | Strategies are interchangeable at the call site; the engine only knows the method name |
| `Money.__add__/__sub__/__lt__/__eq__/__hash__` | [`fine.py:66`](../src/smartlms/domain/fine.py#L66) | Fines add and compare like numbers while staying a distinct type: `Money.of(5) + 3` is a loud `TypeError`, not a silent unit bug. `min()`/`max()`/`sorted()` work for free |
| `Book.__eq__` / `__hash__` on ISBN | [`book.py:351`](../src/smartlms/domain/book.py#L351) | Two records of the same title *are* the same book, so `set(books)` deduplicates and books work as dict keys — used by `CombinedSearch` to merge hits |
| `functools.total_ordering` | [`Book`](../src/smartlms/domain/book.py#L115), [`Money`](../src/smartlms/domain/fine.py#L26) | One `__lt__` gives `<= > >=` and `sorted(library)` a shelf listing |
| `Library.__len__/__contains__/__iter__/__getitem__` | [`library.py:84`](../src/smartlms/domain/library.py#L84) | The catalogue *is* a collection: `len(library)`, `"B001" in library`, `for book in library`, `library["B001"]` |
| `functools.singledispatchmethod` | [`Library.add`](../src/smartlms/domain/library.py#L61) | Dispatches on the runtime type of the argument: `add(book)` and `add(member)` |

**Overriding vs overloading.** Python has method **overriding** (a subclass
replaces a method, resolved through the MRO) but no C++/Java **overloading**:
a class body is executed top to bottom and `def add` simply rebinds the name, so
a second `def add` would erase the first. Dispatch on argument type is therefore
explicit and registered — `@singledispatchmethod` with `@add.register` — rather
than resolved by the compiler from static types.

## 7. Exception hierarchy

```
SmartLMSError
├── NotFoundError → BookNotFoundError · UserNotFoundError
│                   TransactionNotFoundError · RequestNotFoundError
├── BookUnavailableError      ├── MemberLimitExceededError
├── FineLimitExceededError    ├── InvalidISBNError
├── InvalidStateError         ├── AuthenticationError
├── UserAlreadyExistsError    ├── WaiverNotAllowedError
├── ValidationError           └── PersistenceError
```

Defined in [`domain/exceptions.py:15`](../src/smartlms/domain/exceptions.py#L15). Every
exception carries **structured context** as attributes, not just a message:
`BookNotFoundError("B001").book_id`, `MemberLimitExceededError.limit`,
`FineLimitExceededError.balance`. Interfaces use that to react — the web layer
turns any `SmartLMSError` into a friendly flash message
([`app.py:88`](../src/smartlms/interfaces/web/app.py#L88)) while unexpected
exceptions still 500 and get logged.

This is inheritance doing real work: `except NotFoundError` catches four leaf
types; `except SmartLMSError` catches everything the library raises without
swallowing `KeyboardInterrupt` or a genuine bug.

There is **no bare `except:` and no `except Exception: pass`** anywhere —
`test_no_bare_except_anywhere` walks the AST of every module and fails CI if one
appears. The old code had one bare except and 61 blocks that logged and returned
`None`, which is why a missing book and a dead database looked identical to callers.

## 8. Composition and aggregation

**Composition** — owns it, lifetime-bound (the "Heart" relationship):

| Whole | Part | Evidence |
|---|---|---|
| `Book` | `ISBN` | [`book.py:154`](../src/smartlms/domain/book.py#L154) — created with the book, meaningless without it |
| `IssueTransaction` | `DateRange` | [`transaction.py:275`](../src/smartlms/domain/transaction.py#L275) — the loan period exists only as part of the loan |
| `Member` | `BorrowingRecord` | [`user.py:337`](../src/smartlms/domain/user.py#L337) — created in `__init__`, reachable only through the member, dies with them |
| `AuditableMixin` | `AuditLog` | [`user.py:506`](../src/smartlms/domain/user.py#L506) |
| `FineCalculator` | `FinePolicy` | [`fine.py:157`](../src/smartlms/domain/fine.py#L157) |

**Aggregation** — uses it, independent lifetime (the "Department/Employee"
relationship):

| Holder | Held | Evidence |
|---|---|---|
| `Library` | `Member`s and `Book`s | [`library.py:29`](../src/smartlms/domain/library.py#L29) — destroy the `Library` object and every member still exists |
| `InventoryService` | a `UnitOfWork` (repository port) | [`inventory.py:53`](../src/smartlms/services/inventory.py#L53) — injected, shared, outlives any call |
| `Member` | book **ids** on loan | [`user.py:44`](../src/smartlms/domain/user.py#L44) — the books outlive the membership, so the record holds references, not books |
| every service | a `Clock` | injected, one per application |

**Delegation**:

* [`Librarian.generate_report`](../src/smartlms/domain/user.py#L661) hands the work
  to a composed `ReportGenerator` instead of inheriting from it — a librarian is
  not a kind of report.
* [`Library.search`](../src/smartlms/domain/library.py#L137) forwards to a composed
  search engine.
* [`HybridStrategy`](../src/smartlms/services/recommendations/hybrid.py#L10) holds
  `(strategy, weight)` pairs and delegates to each.

**Dynamic composition** — collaborators swapped after construction:

| Setter | Where | Test |
|---|---|---|
| `RecommendationEngine.set_strategy` | [`engine.py:55`](../src/smartlms/services/recommendations/engine.py#L55) | `test_strategy_can_be_swapped_mid_flight` |
| `SearchEngine.set_strategy` | [`engine.py:42`](../src/smartlms/services/search/engine.py#L42) | `test_search_strategy_swap` |
| `FineCalculator.set_policy` | [`fine.py:160`](../src/smartlms/domain/fine.py#L160) | `test_fine_policy_swap_changes_new_fines` |
| `Library.set_search_engine` | [`library.py:133`](../src/smartlms/domain/library.py#L133) | — |

**Composition alongside inheritance — the worked example.** `Librarian`
*inherits* from `Staff` (is-a: a librarian is a staff member, and every staff
attribute applies) while *composing* an `AuditLog` (has-a: the log is a
collaborator that could be swapped for a database-backed one without changing
what a librarian is). The test `test_librarian_composes_an_audit_log` pins both
halves.

### Where I chose composition over inheritance, and why

**1. `SearchEngine` had eight methods; now it has one strategy.**
Before, `SearchEngine` was a single class with `search_by_title`,
`search_by_author`, `search_by_genre`, `search_by_isbn`, `search_all`, plus
sorting helpers — 196 lines of near-identical loops. Adding "search by year"
meant editing the class and every caller that needed the new method name.

```python
# before: utils/search_engine.py
engine = SearchEngine(books)
results = engine.search_by_title(query)  # caller picks the method

# after
engine.set_strategy("title")  # or pass a strategy object
results = engine.search(query, books)  # caller never changes
```

The obvious "OOP" move would have been `TitleSearchEngine(SearchEngine)`. That
is wrong: a title search is not a *kind of* engine, it is a *policy the engine
uses*. Composition keeps one engine and makes strategies data.

**2. `BookRecommendationEngine` mixed the blend into the engine.**
Before, `recommend(strategy="hybrid")` ran a 40-line `if` block that called four
strategies and applied hard-coded weights inside the engine. Now
[`HybridStrategy`](../src/smartlms/services/recommendations/hybrid.py#L10) *is* a
strategy that composes the others with weights passed in, so the engine treats
"hybrid" exactly like any other strategy and the blend can be re-weighted, or a
fifth signal added (the torch recommender), without touching the engine.

**3. Reports.** Before, `ReportGenerator` had five `generate_*_report` methods
returning ad-hoc dicts. Now it composes a list of `ReportSection` objects, so
"daily summary" is three existing sections in a list rather than a sixth method
that duplicates the other two.

## 9. Modules and packages

The whole of [ARCHITECTURE.md](ARCHITECTURE.md) is this concept. In short:

* **Package** = directory with `__init__.py`; **module** = one `.py` file.
  `smartlms.domain` is a package; `smartlms.domain.book` is a module.
* Each `__init__.py` defines `__all__` explicitly
  ([`domain/__init__.py`](../src/smartlms/domain/__init__.py)) so
  `from smartlms.domain import Member` works while `base`, `protocols` and
  friends stay implementation detail.
* **Absolute imports throughout** (`from smartlms.domain.book import Book`),
  never `from ..domain import Book`: absolute imports say where a name comes
  from without the reader counting dots, and they keep working when a module moves.
* **`_internal/`** and `_`-prefixed names mark private components:
  [`smartlms/_internal/passwords.py`](../src/smartlms/_internal/passwords.py) is
  used by the domain and the migration script but is not public API.
* Grouping is **by functionality, not by type** — the old `utils/` held
  persistence, services, domain policy and UI theming at once, which is what
  forced a "utility" module to import a database.

## 10. PyTorch

[`services/recommendations/neural.py`](../src/smartlms/services/recommendations/neural.py),
installed with `pip install -e ".[ml]"`.

| Lecture point | Where |
|---|---|
| `nn.Embedding` for members and books | [`neural.py:87`](../src/smartlms/services/recommendations/neural.py#L87) |
| Inheriting from `nn.Module` **and** our ABC | [`neural.py:56`](../src/smartlms/services/recommendations/neural.py#L56) |
| `super().__init__()` initialising the parameter registry | [`neural.py:81`](../src/smartlms/services/recommendations/neural.py#L81) |
| Forward pass | [`neural.py:96`](../src/smartlms/services/recommendations/neural.py#L96) |
| Loss, `loss.backward()`, `optimizer.step()` | [`neural.py:155`](../src/smartlms/services/recommendations/neural.py#L155) |
| `optimizer.zero_grad()` + why gradients accumulate | [`neural.py:150`](../src/smartlms/services/recommendations/neural.py#L150) |
| Device handling and `.cpu().numpy()` | [`neural.py:91`](../src/smartlms/services/recommendations/neural.py#L91), [`neural.py:196`](../src/smartlms/services/recommendations/neural.py#L196) |
| Graceful degradation without torch | [`neural.py:34`](../src/smartlms/services/recommendations/neural.py#L34), [`app.py:126`](../src/smartlms/app.py#L126) |

**Honest scope**: with a few dozen books and a handful of loans, learned
embeddings are noise. This module exists to demonstrate the PyTorch lecture on
the project's own data, and the heuristic strategies remain the default. The
README says the same thing rather than calling it "AI-powered".

## 11. What I deliberately did **not** do

| Not done | Why |
|---|---|
| `typing.Self` | It is Python **3.11+**, and the project supports 3.10 (CI runs 3.10/3.11/3.12). Alternative constructors use a bound `TypeVar` instead, which gives the same subclass-aware typing on 3.10 |
| `import-linter` | A dependency plus a contract file to enforce one rule that [`tests/test_architecture.py`](../tests/test_architecture.py) already enforces in ~15 lines of `ast`, with better error messages |
| A `cli/` package with subcommand modules | `__main__.py` (~90 lines with four subcommands) covers it. A package of one-function modules would be scaffolding |
| `Member.__fine_balance` as a full payments feature | The balance, `apply_fine`/`pay_fine` and the borrowing cut-off are implemented and tested, but there is **no payment ledger** — a fine paid is simply subtracted. Recording payments as transactions would be a new feature, not a refactor |
| Deep learning that actually beats the heuristics | See §10 |
| An `Employee`/`Department` example | The curriculum's aggregation example is `Library`/`Member`, which this system genuinely has. Adding a department hierarchy for its own sake would be the box-ticking the brief warns against |
