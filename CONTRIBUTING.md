# Contributing to SmartLMS

## Setting up

```bash
python -m venv .venv && .venv/Scripts/activate      # Linux/macOS: source .venv/bin/activate
pip install -e ".[dev]"
pre-commit install
python -m smartlms seed
```

## Running the checks

Everything CI runs, in the order it runs them:

```bash
ruff check .            # lint
ruff format --check .   # formatting
mypy src                # types (strict on domain and services)
pytest --cov            # tests, 80% coverage gate
python scripts/smoke_test.py
```

`pre-commit run --all-files` covers the first three plus whitespace, private-key
and large-file checks. The hook runs automatically on commit once installed.

## Branches

| Branch | Purpose |
|---|---|
| `main` | Always releasable |
| `feature/<short-name>` | New functionality |
| `fix/<short-name>` | Bug fixes |
| `refactor/<short-name>` | Restructuring with no behaviour change |
| `docs/<short-name>` | Documentation only |
| `chore/<short-name>` | Tooling, dependencies, CI |

Branch from `main`, keep the branch focused, open a pull request. This project
is small enough not to need a long-lived `develop` branch; if that changes,
update this file first.

## Commits

[Conventional Commits](https://www.conventionalcommits.org/):

```
<type>(<scope>): <summary in the imperative, lower case, no full stop>

<body: what changed and why, wrapped at 72 columns>
```

Types: `feat`, `fix`, `refactor`, `perf`, `test`, `docs`, `build`, `ci`, `chore`.
Scopes follow the layers: `domain`, `services`, `persistence`, `web`, `desktop`,
`cli`, `deps`. A breaking change gets `!` after the scope and a
`BREAKING CHANGE:` footer.

```
feat(services): add reservation queue notifications
fix(domain): keep borrowing history when a member has nothing on loan
refactor!: remove the superseded top-level packages
```

One logical change per commit. `git log --oneline` should read as a story.

## Where code goes

| Kind of change | Layer |
|---|---|
| A business rule or invariant | `domain/` — with a unit test |
| Orchestration across entities and storage | `services/` |
| A new query or a schema change | `persistence/` — and a migration |
| A page, route, screen or widget | `interfaces/` — no business logic |
| A tunable value | `config.py` + `.env.example` — never a literal |

Rules that must hold (each has a test in
[`tests/test_architecture.py`](tests/test_architecture.py)):

* `domain` imports nothing above it and does no I/O.
* `services` import repository **ports**, never a concrete adapter.
* No bare `except:` and no `except Exception: pass`.
* No `print()` in library code — use `logging.getLogger(__name__)`.
* No SQL built by string formatting; parameters only.

## Tests

Mirror the source tree: `tests/domain/`, `tests/services/`,
`tests/persistence/`, `tests/interfaces/`. Use the `library` fixture for an app
with books and members, and the `clock` fixture to move time instead of sleeping.
Prefer the in-memory adapter; use SQLite only when testing SQLite.

New behaviour needs a test. A bug fix needs a test that fails without the fix —
`test_defensive_copies` and the borrowing-history regression exist because two
real bugs were caught that way.

## Documentation

Update alongside the code:

* Public API or layering change → `docs/ARCHITECTURE.md`
* Anything demonstrating an OOP concept → `docs/CONCEPTS.md` (keep the
  `file:line` references accurate)
* A judgement call a reviewer might question → an ADR in `docs/DECISIONS.md`
* Anything user-visible → `CHANGELOG.md` under `Unreleased`

## Reporting a security issue

Open an issue for anything non-sensitive. For a vulnerability that could affect
a running deployment, contact the maintainer directly rather than filing a
public issue.
