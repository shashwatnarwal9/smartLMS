# SmartLMS — Smart Library Management System

[![CI](https://github.com/shashwatnarwal9/smartLMS/actions/workflows/ci.yml/badge.svg)](https://github.com/shashwatnarwal9/smartLMS/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![Coverage 91%](https://img.shields.io/badge/coverage-91%25-brightgreen.svg)](#testing)
[![Checked with mypy](https://img.shields.io/badge/mypy-strict-2a6db2.svg)](https://mypy-lang.org/)
[![Ruff](https://img.shields.io/badge/lint-ruff-d7ff64.svg)](https://docs.astral.sh/ruff/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

A library management system with a **Flask web interface** and a **Tkinter
desktop app** over one shared, tested core. Members browse, request, renew,
reserve and return books; librarians manage the catalogue, approve requests and
run reports; fines accrue automatically on overdue loans.

It is also a worked example of object-oriented design in Python — the OOP
concepts are mapped to real code, line by line, in
[docs/CONCEPTS.md](docs/CONCEPTS.md).

## Quickstart

```bash
git clone https://github.com/shashwatnarwal9/smartLMS.git
cd smartLMS
python -m venv .venv && .venv/Scripts/activate      # Linux/macOS: source .venv/bin/activate
pip install -e ".[dev]"

cp .env.example .env                                # optional, but read it before deploying
python -m smartlms seed                             # sample books + demo accounts
python -m smartlms web                              # http://127.0.0.1:5000
python -m smartlms desktop                          # the Tkinter app
```

`python main.py` and `python web_app.py` still work — they are thin shims over
the same entry points.

> **Demo credentials.** Seeded accounts use **the account name as the password** —
> `admin` / `admin`, `member1` / `member1` — so a demo needs no password wrangling.
> They are still stored as salted PBKDF2 hashes, and registration and password
> change still enforce the strength rules; only the sample fixture is allowed to
> plant them. **Before putting this on a network**, re-seed with
> `smartlms seed --force --random-passwords`, which generates unguessable
> passwords and forces a change at first login.

## Commands

| Command | What it does |
|---|---|
| `smartlms web` | Run the Flask development server |
| `smartlms desktop` | Launch the Tkinter app (the default with no subcommand) |
| `smartlms seed [--force] [--random-passwords]` | Create sample books and accounts |
| `smartlms inspect` | Print a summary of the database |
| `python scripts/migrate_passwords.py` | Upgrade a pre-2.0 database, report weak hashes |
| `python scripts/query_db.py` | Dump users, books and transactions |
| `python scripts/smoke_test.py` | Import every module and boot both apps |

## Features

**Members** — browse and search the catalogue (title, author, genre, ISBN, or
everything at once); request a book; renew a loan (twice, if it is not overdue);
reserve a title whose copies are all out and get notified when one returns;
return a book and see the fine; personalised recommendations with a strategy
picker; badges; light/dark theme.

**Librarians** — add books with optional PDFs; approve or reject requests; issue
and return at the desk; see who is overdue and what they owe; generate inventory,
daily-activity, fine and member-activity reports. Head librarians can waive fines
above a librarian's limit.

**Under the hood** — fines are `Decimal` money with a configurable rate and cap;
loans, renewals and reservations are separate transaction types; every operation
runs in one database transaction; notifications persist across restarts.

## Recommendations

Five interchangeable strategies, swappable at runtime:

| Strategy | Signal |
|---|---|
| `genre` | Genres this member has borrowed before |
| `popularity` | Most-issued titles in the last 30 days |
| `recent` | Newest arrivals, preferring the member's genres |
| `collaborative` | Jaccard similarity over borrowing history |
| `hybrid` *(default)* | A weighted blend of the four |
| `neural` *(optional)* | Learned embeddings — `pip install -e ".[ml]"` |

The first five are heuristics, not machine learning, and the docs say so. The
optional `neural` strategy is a genuine PyTorch `nn.Module` trained on the
transaction history; on a catalogue of a few dozen books it is a demonstration
of the technique rather than an improvement on the heuristics, and the app runs
happily without torch installed.

## Architecture

```
src/smartlms/
├── domain/          pure business entities — no I/O, no SQL, no UI
├── services/        orchestration over repository ports
│   ├── search/          one strategy per module
│   └── recommendations/ one strategy per module (+ optional neural)
├── persistence/     ports (ABCs) + SQLite and in-memory adapters
├── interfaces/      web (Flask blueprints) · desktop (Tkinter)
├── _internal/       private helpers (password hashing, id generation)
├── app.py           composition root: builds and wires every service
├── config.py        settings from SMARTLMS_* environment variables
└── logging_setup.py the one place logging is configured
```

Dependencies point one way — `interfaces → services → domain` — and a test walks
the import graph to prove it. Full picture, including package and class
diagrams: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

```python
from smartlms import SmartLMS

app = SmartLMS.from_settings()
app.inventory.issue_book("B001", "member1")  # raises BookUnavailableError, etc.
app.reports.generate("daily")
len(app.library())  # the catalogue is a container
```

## Configuration

Every setting is an environment variable with a sane default — see
[.env.example](.env.example). The ones that matter:

| Variable | Default | Notes |
|---|---|---|
| `SMARTLMS_DB_PATH` | `smartlms.db` | SQLite file |
| `SMARTLMS_SECRET_KEY` | *random per start* | **Set this in production**, or sessions die on restart |
| `SMARTLMS_LOAN_DAYS` | `14` | Loan length |
| `SMARTLMS_FINE_RATE` | `5.00` | Per day overdue |
| `SMARTLMS_MAX_FINE` | `500.00` | Cap per loan |
| `SMARTLMS_MAX_BOOKS` | `5` | Books on loan per member |
| `SMARTLMS_DEBUG` | `0` | Never enable in production |

## Testing

```bash
pytest                      # 240+ tests
pytest --cov                # 91% coverage, gate at 80%
ruff check . && ruff format --check . && mypy src
pre-commit run --all-files
python scripts/smoke_test.py
```

The suite covers domain invariants, both storage adapters against one contract,
service integration (issue → overdue → return → fine, on a frozen clock), web
authorisation and CSRF, a legacy-database migration, and the OOP mechanics
themselves — ABC instantiation refusal, MRO order, name mangling, property
validation, strategy swapping and polymorphic dispatch.

## Upgrading from 1.x

Open your existing `smartlms.db` with the new code and it migrates in place:
schema, member loans (with due dates recovered from open transactions), and
password format. Old passwords keep working and are re-hashed on next login.
If your database still uses the published `admin123` / `pass123`, run:

```bash
python scripts/migrate_passwords.py --reset-legacy
```

See [CHANGELOG.md](CHANGELOG.md) for everything that changed, including what was
removed.

## Documentation

| Document | Contents |
|---|---|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Layers, package/class diagrams, module & package conventions |
| [docs/CONCEPTS.md](docs/CONCEPTS.md) | Every OOP concept → file:line, with justification |
| [docs/MRO.md](docs/MRO.md) | C3 linearisation of the real hierarchy, worked by hand |
| [docs/DECISIONS.md](docs/DECISIONS.md) | Architecture decision records, compromises, known gaps |
| [docs/AUDIT.md](docs/AUDIT.md) | The pre-refactor audit this work started from |
| [docs/VIVA_QUESTIONS.md](docs/VIVA_QUESTIONS.md) | Coursework Q&A |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Branches, commits, how to run the checks |

## Licence

MIT — see [LICENSE](LICENSE).
