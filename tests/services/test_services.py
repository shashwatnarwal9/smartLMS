"""Auth, search, recommendations, requests, reporting, analytics and notifications."""

from __future__ import annotations

import pytest

from smartlms import SmartLMS
from smartlms.domain.book import Book
from smartlms.domain.clock import FixedClock
from smartlms.domain.exceptions import (
    AuthenticationError,
    InvalidStateError,
    UserAlreadyExistsError,
    UserNotFoundError,
    ValidationError,
)
from smartlms.domain.fine import Money
from smartlms.domain.request import RequestStatus
from smartlms.domain.user import HeadLibrarian, Member
from smartlms.services.recommendations.genre import GenreStrategy
from smartlms.services.recommendations.popularity import PopularityStrategy
from smartlms.services.search.author import AuthorSearch
from smartlms.services.search.isbn import IsbnSearch
from smartlms.services.search.title import TitleSearch


# --- auth ---------------------------------------------------------------------------------
def test_authenticate_success_and_failure(library: SmartLMS) -> None:
    user = library.auth.authenticate("member1", "member-pass-1")
    assert isinstance(user, Member)
    with pytest.raises(AuthenticationError):
        library.auth.authenticate("member1", "wrong")
    with pytest.raises(AuthenticationError):
        library.auth.authenticate("nobody", "member-pass-1")


def test_error_message_does_not_leak_whether_the_user_exists(library: SmartLMS) -> None:
    missing = pytest.raises(AuthenticationError)
    with missing as no_user:
        library.auth.authenticate("nobody", "x")
    with pytest.raises(AuthenticationError) as bad_password:
        library.auth.authenticate("member1", "x")
    assert str(no_user.value) == str(bad_password.value) == "Invalid credentials"


def test_passwords_are_salted_and_never_stored_in_clear(library: SmartLMS) -> None:
    library.auth.register_member("twin1", "Twin One", "t1@example.com", "identical-pass")
    library.auth.register_member("twin2", "Twin Two", "t2@example.com", "identical-pass")
    first = library.auth.get_user("twin1").password_hash
    second = library.auth.get_user("twin2").password_hash
    assert first != second  # per-user salt
    assert "identical-pass" not in first
    assert first.startswith("pbkdf2_sha256$")


def test_legacy_sha256_login_is_upgraded_transparently(library: SmartLMS) -> None:
    import hashlib

    member = library.auth.get_user("member1")
    member._password_hash = hashlib.sha256(b"old-password").hexdigest()  # pre-refactor format
    with library.uow:
        library.uow.users.save(member)
    assert library.auth.get_user("member1").password_needs_rehash()

    library.auth.authenticate("member1", "old-password")  # still works
    upgraded = library.auth.get_user("member1")
    assert upgraded.password_hash.startswith("pbkdf2_sha256$")
    assert not upgraded.password_needs_rehash()
    assert library.auth.authenticate("member1", "old-password")  # and keeps working


def test_registration_rules(library: SmartLMS) -> None:
    with pytest.raises(UserAlreadyExistsError):
        library.auth.register_member("member1", "Dup", "d@example.com", "another-pass")
    with pytest.raises(ValidationError):
        library.auth.register_member("ab", "Too Short", "s@example.com", "another-pass")
    with pytest.raises(ValidationError):
        library.auth.register_member("bad id!", "Bad", "b@example.com", "another-pass")
    with pytest.raises(ValidationError):
        library.auth.register_member("okid", "Bad Email", "nope", "another-pass")


def test_change_password_and_theme(library: SmartLMS) -> None:
    library.auth.change_password("member1", "member-pass-1", "brand-new-pass")
    assert library.auth.authenticate("member1", "brand-new-pass")
    with pytest.raises(AuthenticationError):
        library.auth.change_password("member1", "member-pass-1", "x-again")
    library.auth.set_theme("member1", "dark")
    assert library.auth.get_user("member1").theme_preference == "dark"
    with pytest.raises(UserNotFoundError):
        library.auth.set_theme("ghost", "dark")


def test_head_librarian_is_persisted_as_such(library: SmartLMS) -> None:
    assert isinstance(library.auth.get_user("admin"), HeadLibrarian)


# --- search --------------------------------------------------------------------------------
def test_search_strategies(library: SmartLMS, books: list[Book]) -> None:
    assert [b.title for b in TitleSearch().search("clean", books)] == ["Clean Code"]
    assert [b.title for b in AuthorSearch().search("orwell", books)] == ["1984"]
    assert [b.title for b in IsbnSearch().search("978-0-451-52493-5", books)] == ["1984"]
    assert TitleSearch().search("", books) == []


def test_combined_search_deduplicates_and_ranks(library: SmartLMS, books: list[Book]) -> None:
    results = library.search.search("code", books)
    assert [b.title for b in results] == ["Clean Code"]
    assert len(library.search.search("fiction", books)) == 2  # genre hits


def test_search_strategy_swap(library: SmartLMS, books: list[Book]) -> None:
    library.search.set_strategy("author")
    assert library.search.strategy.key == "author"
    assert library.search.search("orwell", books)
    assert library.search.search("clean", books) == []  # title match no longer applies
    library.search.set_strategy(TitleSearch())
    assert library.search.search("clean", books)
    with pytest.raises(KeyError):
        library.search.set_strategy("nonsense")


# --- recommendations ----------------------------------------------------------------
def test_recommendations_reflect_borrowing(library: SmartLMS, clock: FixedClock) -> None:
    library.inventory.issue_book("B001", "member1")  # Fiction
    clock.advance(days=1)
    library.inventory.return_book("B001", "member1")
    picks = library.recommendations.recommend_for("member1", strategy="genre", limit=5)
    assert [b.title for b in picks] == ["Pride and Prejudice"]  # the other Fiction title


def test_strategy_can_be_swapped_mid_flight(library: SmartLMS) -> None:
    assert library.recommendations.strategy.key == "hybrid"
    library.recommendations.set_strategy("popularity")
    assert isinstance(library.recommendations.strategy, PopularityStrategy)
    library.recommendations.set_strategy(GenreStrategy())
    assert isinstance(library.recommendations.strategy, GenreStrategy)
    with pytest.raises(KeyError):
        library.recommendations.set_strategy("telepathy")


def test_collaborative_filtering_uses_similar_members(library: SmartLMS, clock: FixedClock) -> None:
    for book_id in ("B001", "B002"):
        library.inventory.issue_book(book_id, "member2")
        clock.advance(days=1)
        library.inventory.return_book(book_id, "member2")
    library.inventory.issue_book("B001", "member1")
    clock.advance(days=1)
    library.inventory.return_book("B001", "member1")

    picks = library.recommendations.recommend_for("member1", strategy="collaborative", limit=5)
    assert [b.title for b in picks] == ["Clean Code"]


def test_recommendations_require_a_member(library: SmartLMS) -> None:
    with pytest.raises(UserNotFoundError):
        library.recommendations.recommend_for("admin")


def test_explanation_is_human_readable(library: SmartLMS, books: list[Book]) -> None:
    member = library.auth.get_user("member1")
    assert isinstance(member, Member)
    member.note_genre("Fiction")
    text = library.recommendations.explain(books[0], member)
    assert "Fiction" in text


# --- requests -----------------------------------------------------------------------
def test_request_lifecycle(library: SmartLMS) -> None:
    request = library.requests.create("B002", "member1")
    assert request.is_pending
    assert len(library.requests.pending()) == 1

    library.requests.approve(request.id, "admin")
    stored = library.requests.for_member("member1")[0]
    assert stored.status is RequestStatus.COMPLETED
    assert stored.transaction_id is not None
    member = library.auth.get_user("member1")
    assert isinstance(member, Member)
    assert member.borrowed_books == ["B002"]


def test_duplicate_and_impossible_requests_are_refused(library: SmartLMS) -> None:
    library.requests.create("B002", "member1")
    with pytest.raises(InvalidStateError, match="already requested"):
        library.requests.create("B002", "member1")
    library.inventory.issue_book("B001", "member1")
    with pytest.raises(InvalidStateError, match="already have this book"):
        library.requests.create("B001", "member1")


def test_failed_issue_leaves_the_request_pending(library: SmartLMS) -> None:
    library.inventory.issue_book("B001", "member2")  # takes the only copy
    request = library.requests.create("B001", "member1")
    with pytest.raises(Exception, match="No copies"):
        library.requests.approve(request.id, "admin")
    assert library.requests.for_member("member1")[0].is_pending


def test_reject_and_cancel(library: SmartLMS) -> None:
    request = library.requests.create("B002", "member1")
    library.requests.reject(request.id, "reserved for a course")
    assert library.requests.for_member("member1")[0].rejection_reason == "reserved for a course"

    second = library.requests.create("B003", "member1")
    library.requests.cancel(second.id, "member1")
    assert library.requests.list_all(RequestStatus.CANCELLED)
    third = library.requests.create("B004", "member1")
    with pytest.raises(InvalidStateError, match="your own"):
        library.requests.cancel(third.id, "member2")


# --- notifications ------------------------------------------------------------------
def test_notifications_persist_and_derive(library: SmartLMS, clock: FixedClock) -> None:
    library.inventory.issue_book("B001", "member1")
    stored = library.notifications.stored("member1")
    assert any("due back" in n.message for n in stored)  # pushed by the service

    clock.advance(days=20)
    derived = library.notifications.derived("member1")
    assert any("overdue" in n.message for n in derived)  # computed, not stored

    library.notifications.mark_all_read("member1")
    assert library.notifications.stored("member1", unread_only=True) == []
    library.notifications.clear("member1")
    assert library.notifications.stored("member1") == []


def test_overdue_by_member_groups_and_totals(library: SmartLMS, clock: FixedClock) -> None:
    library.inventory.issue_book("B001", "member1")
    library.inventory.issue_book("B002", "member1")
    clock.advance(days=20)
    summaries = library.notifications.overdue_by_member()
    assert len(summaries) == 1
    assert summaries[0].member_name == "John Doe"
    assert summaries[0].count == 2
    assert summaries[0].total_fine == Money.of(60)


# --- reporting ----------------------------------------------------------------------
def test_reports_are_built_from_sections(library: SmartLMS, clock: FixedClock, tmp_path) -> None:
    library.inventory.issue_book("B001", "member1")
    clock.advance(days=20)
    library.inventory.return_book("B001", "member1")

    inventory = library.reports.generate("inventory")
    assert inventory.sections[0].summary["Titles"] == 4

    daily = library.reports.generate("daily")
    assert [s.heading.split(" on ")[0] for s in daily.sections[:2]] == ["Issues", "Returns"]
    assert daily.sections[1].summary["Fines charged"] == "$30.00"

    activity = library.reports.generate("member_activity", member_id="member1")
    assert activity.sections[0].summary["Books issued"] == 1

    written = library.reports.export_text(daily, tmp_path / "report.txt")
    assert "Daily Summary" in written.read_text(encoding="utf-8")


def test_librarian_delegates_report_generation(library: SmartLMS) -> None:
    librarian = library.auth.get_user("admin")
    assert isinstance(librarian, HeadLibrarian)
    report = librarian.generate_report(library.reports, "inventory")
    assert report.title == "Inventory Report"
    assert librarian.reports_generated == 1  # ReportingMixin counted it
    assert librarian.audit_log.entries[-1]["action"] == "report_generated"


# --- analytics ----------------------------------------------------------------------
def test_member_statistics(library: SmartLMS, clock: FixedClock) -> None:
    library.inventory.issue_book("B001", "member1")
    clock.advance(days=2)
    library.inventory.return_book("B001", "member1")
    library.inventory.issue_book("B002", "member1")

    stats = library.analytics.statistics("member1")
    assert stats.total_issued == 2
    assert stats.total_returned == 1
    assert stats.on_time_returns == 1
    assert stats.on_time_rate == 1.0
    assert stats.currently_borrowed == 1
    assert stats.most_read_genre in {"Fiction", "Programming"}
    assert stats.loans[0].book.book_id == "B002"


def test_badges_are_earned_not_given(library: SmartLMS, clock: FixedClock) -> None:
    assert library.badges.for_member("member1") == []
    for book_id in ("B001", "B002", "B003"):
        library.inventory.issue_book(book_id, "member1")
        clock.advance(days=1)
        library.inventory.return_book(book_id, "member1")
    keys = {badge.key for badge in library.badges.for_member("member1")}
    assert "reader" in keys
    assert "explorer" in keys  # three different genres


def test_statistics_require_a_member(library: SmartLMS) -> None:
    with pytest.raises(UserNotFoundError):
        library.analytics.statistics("admin")
