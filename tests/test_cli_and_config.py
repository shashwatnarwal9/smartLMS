"""Configuration, seeding and the command line."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from smartlms import SmartLMS, __version__
from smartlms.__main__ import main
from smartlms.config import Settings, get_settings
from smartlms.domain.user import HeadLibrarian, Member
from smartlms.logging_setup import configure_logging, get_logger, reset_logging
from smartlms.seed import seed


def test_settings_come_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SMARTLMS_DB_PATH", "/tmp/x.db")
    monkeypatch.setenv("SMARTLMS_FINE_RATE", "2.50")
    monkeypatch.setenv("SMARTLMS_MAX_FINE", "40")
    monkeypatch.setenv("SMARTLMS_LOAN_DAYS", "7")
    monkeypatch.setenv("SMARTLMS_SECRET_KEY", "from-env")
    monkeypatch.setenv("SMARTLMS_LOG_LEVEL", "debug")
    monkeypatch.setenv("SMARTLMS_DEBUG", "true")
    settings = get_settings()
    assert settings.db_path == "/tmp/x.db"
    assert settings.fine_rate == Decimal("2.50")
    assert settings.loan_days == 7
    assert settings.secret_key == "from-env"
    assert settings.secret_key_from_env
    assert settings.log_level == "DEBUG"
    assert settings.debug is True


def test_bad_values_fall_back_to_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SMARTLMS_FINE_RATE", "not-a-number")
    monkeypatch.setenv("SMARTLMS_LOAN_DAYS", "soon")
    monkeypatch.setenv("SMARTLMS_MAX_FINE", "-5")
    settings = get_settings()
    assert settings.fine_rate == Decimal("5.00")
    assert settings.loan_days == 14
    assert settings.max_fine == Decimal("500.00")


def test_secret_key_is_random_when_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SMARTLMS_SECRET_KEY", raising=False)
    first, second = get_settings().secret_key, get_settings().secret_key
    assert first != second  # never a hardcoded constant
    assert len(first) >= 32
    assert not get_settings().secret_key_from_env


def test_settings_drive_domain_policy() -> None:
    SmartLMS.in_memory(Settings(max_books_per_member=2, fine_cutoff=Decimal("10")))
    assert Member.MAX_BOOKS_ALLOWED == 2
    assert str(Member.BORROWING_FINE_CUTOFF) == "$10.00"
    SmartLMS.in_memory(Settings())  # restore the defaults for other tests
    assert Member.MAX_BOOKS_ALLOWED == 5


def test_seed_uses_the_account_name_as_the_password(app: SmartLMS) -> None:
    created = seed(app)
    assert set(created) == {"admin", "member1", "member2", "member3"}
    assert created == {user_id: user_id for user_id in created}
    for user_id in created:
        assert app.auth.authenticate(user_id, user_id)  # demo login works
        assert not app.auth.get_user(user_id).must_change_password
    assert len(app.inventory.list_books()) >= 20
    assert isinstance(app.auth.get_user("admin"), HeadLibrarian)
    assert seed(app) == {}  # idempotent


def test_seed_still_hashes_demo_passwords(app: SmartLMS) -> None:
    """Guessable is not the same as plaintext: the database stores PBKDF2."""
    seed(app)
    stored = app.auth.get_user("admin").password_hash
    assert stored.startswith("pbkdf2_sha256$")
    assert "admin" not in stored.split("$")[-1]


def test_seed_with_random_passwords(app: SmartLMS) -> None:
    created = seed(app, random_passwords=True)
    assert all(len(password) >= 12 for password in created.values())
    assert len(set(created.values())) == 4  # all different
    assert app.auth.get_user("member1").must_change_password


def test_seed_force_resets_existing_accounts(app: SmartLMS) -> None:
    seed(app)
    app.auth.change_password("member1", "member1", "something-else")
    reset = seed(app, force=True)
    assert set(reset) == {"admin", "member1", "member2", "member3"}
    assert app.auth.authenticate("member1", "member1")  # back to the demo password


def test_demo_passwords_bypass_only_the_seed_path(app: SmartLMS) -> None:
    """Registration still rejects what the seed is allowed to plant."""
    from smartlms.domain.exceptions import ValidationError

    with pytest.raises(ValidationError):
        app.auth.register_member("shortpw", "Short", "s@example.com", "admin")


def test_seeded_books_have_valid_unique_isbns(app: SmartLMS) -> None:
    seed(app)
    isbns = [str(book.isbn) for book in app.inventory.list_books()]
    assert len(isbns) == len(set(isbns))


def test_library_aggregate_from_the_app(library: SmartLMS) -> None:
    aggregate = library.library()
    assert len(aggregate) == 4
    assert "B001" in aggregate
    assert aggregate.search("clean")[0].title == "Clean Code"
    assert len(aggregate.members) == 2


def test_cli_version(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--version"]) == 0
    assert __version__ in capsys.readouterr().out


def test_cli_seed_and_inspect(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("SMARTLMS_DB_PATH", str(tmp_path / "cli.db"))
    assert main(["seed"]) == 0
    output = capsys.readouterr().out
    assert "admin" in output and "the password is the account name" in output

    assert main(["inspect"]) == 0
    summary = capsys.readouterr().out
    assert "titles" in summary and "transactions" in summary

    assert main(["seed"]) == 0
    assert "Nothing to seed" in capsys.readouterr().out


def test_logging_is_configured_once() -> None:
    reset_logging()
    first = configure_logging("DEBUG")
    second = configure_logging("INFO")
    assert first is second
    assert len(first.handlers) == 1  # not stacked on repeat calls
    assert get_logger("smartlms.test").name == "smartlms.test"
    reset_logging()


def test_logging_can_write_to_a_file(tmp_path: Path) -> None:
    reset_logging()
    logger = configure_logging("INFO", str(tmp_path / "logs" / "app.log"))
    logger.info("hello file")
    assert (
        (tmp_path / "logs" / "app.log").read_text(encoding="utf-8").strip().endswith("hello file")
    )
    reset_logging()


def test_app_repr_and_close(tmp_path: Path) -> None:
    app = SmartLMS.from_settings(Settings(db_path=str(tmp_path / "repr.db")))
    assert "SQLiteUnitOfWork" in repr(app)
    app.close()
