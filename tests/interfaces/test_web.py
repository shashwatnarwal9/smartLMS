"""Web interface: routing, authorisation, CSRF and the security fixes."""

from __future__ import annotations

import re

import pytest
from flask.testing import FlaskClient

from smartlms import SmartLMS
from smartlms.domain.clock import FixedClock


def token(client: FlaskClient, path: str = "/login") -> str:
    """Pull the CSRF token out of a rendered page."""
    html = client.get(path).get_data(as_text=True)
    match = re.search(r'name="csrf_token" value="([^"]+)"', html)
    assert match, f"no CSRF token on {path}"
    return match.group(1)


def login(client: FlaskClient, user_id: str, password: str) -> str:
    response = client.post(
        "/login",
        data={"user_id": user_id, "password": password, "csrf_token": token(client)},
        follow_redirects=True,
    )
    return response.get_data(as_text=True)


@pytest.fixture
def member_client(web_client: FlaskClient) -> FlaskClient:
    login(web_client, "member1", "member-pass-1")
    return web_client


@pytest.fixture
def librarian_client(web_client: FlaskClient) -> FlaskClient:
    login(web_client, "admin", "admin-pass-1")
    return web_client


# --- authentication ---------------------------------------------------------------------
def test_login_and_logout(web_client: FlaskClient) -> None:
    assert "Welcome back, John Doe" in login(web_client, "member1", "member-pass-1")
    assert "My borrowed books" in web_client.get("/member/my-books").get_data(as_text=True)
    web_client.get("/logout")
    assert web_client.get("/member/dashboard").status_code == 302


def test_failed_login_does_not_reveal_whether_the_user_exists(web_client: FlaskClient) -> None:
    unknown = login(web_client, "ghost", "whatever")
    wrong = login(web_client, "member1", "whatever")
    assert "Invalid user ID or password." in unknown
    assert "Invalid user ID or password." in wrong


def test_login_page_no_longer_advertises_credentials(web_client: FlaskClient) -> None:
    html = web_client.get("/login").get_data(as_text=True)
    for leak in ("admin123", "pass123", "Default Credentials", "init-data"):
        assert leak not in html


def test_registration_creates_a_member(web_client: FlaskClient, library: SmartLMS) -> None:
    web_client.post(
        "/register",
        data={
            "user_id": "newbie",
            "name": "New Bie",
            "email": "new@example.com",
            "password": "a-good-password",
            "csrf_token": token(web_client, "/register"),
        },
        follow_redirects=True,
    )
    assert library.auth.get_user("newbie").name == "New Bie"


def test_registration_rejects_bad_input(web_client: FlaskClient) -> None:
    html = web_client.post(
        "/register",
        data={
            "user_id": "x",
            "name": "X",
            "email": "nope",
            "password": "short",
            "csrf_token": token(web_client, "/register"),
        },
        follow_redirects=True,
    ).get_data(as_text=True)
    assert "Invalid user_id" in html


# --- authorisation ------------------------------------------------------------------------
@pytest.mark.parametrize(
    "path",
    [
        "/member/dashboard",
        "/member/books",
        "/librarian/dashboard",
        "/librarian/books",
        "/librarian/download-pdf/B001",
        "/change-password",
    ],
)
def test_anonymous_users_are_redirected(web_client: FlaskClient, path: str) -> None:
    assert web_client.get(path).status_code == 302


def test_pdf_download_requires_a_login(web_client: FlaskClient) -> None:
    """The old app had no check here at all: anyone could take every file."""
    response = web_client.get("/librarian/download-pdf/B001")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_members_cannot_reach_librarian_pages(member_client: FlaskClient) -> None:
    html = member_client.get("/librarian/dashboard", follow_redirects=True).get_data(as_text=True)
    assert "for library staff" in html


def test_librarians_cannot_reach_member_pages(librarian_client: FlaskClient) -> None:
    html = librarian_client.get("/member/dashboard", follow_redirects=True).get_data(as_text=True)
    assert "for members" in html


# --- CSRF ---------------------------------------------------------------------------------
@pytest.mark.parametrize(
    "path",
    [
        "/member/request-book/B001",
        "/member/return/B001",
        "/librarian/delete-book/B001",
        "/librarian/issue-return",
        "/toggle-theme",
    ],
)
def test_post_without_a_csrf_token_is_rejected(member_client: FlaskClient, path: str) -> None:
    assert member_client.post(path, data={}).status_code == 400


def test_post_with_a_wrong_csrf_token_is_rejected(member_client: FlaskClient) -> None:
    response = member_client.post("/member/request-book/B001", data={"csrf_token": "forged"})
    assert response.status_code == 400


def test_the_database_reset_route_is_gone(web_client: FlaskClient) -> None:
    """GET /init-data used to delete the database with no authentication."""
    assert web_client.get("/init-data").status_code == 404


# --- member journeys ----------------------------------------------------------------
def test_browse_and_search(member_client: FlaskClient) -> None:
    assert "Clean Code" in member_client.get("/member/books").get_data(as_text=True)
    html = member_client.get("/member/books?search=orwell").get_data(as_text=True)
    assert "1984" in html and "Clean Code" not in html


def test_request_renew_return_flow(
    member_client: FlaskClient, library: SmartLMS, clock: FixedClock
) -> None:
    csrf = token(member_client, "/member/books")
    html = member_client.post(
        "/member/request-book/B002", data={"csrf_token": csrf}, follow_redirects=True
    ).get_data(as_text=True)
    assert "Request submitted" in html

    request_id = library.requests.pending()[0].id
    library.requests.approve(request_id, "admin")

    html = member_client.post(
        "/member/renew/B002", data={"csrf_token": csrf}, follow_redirects=True
    ).get_data(as_text=True)
    assert "Renewed until" in html

    clock.advance(days=40)
    html = member_client.post(
        "/member/return/B002", data={"csrf_token": csrf}, follow_redirects=True
    ).get_data(as_text=True)
    assert "Fine charged" in html


def test_reserve_when_no_copies(member_client: FlaskClient, library: SmartLMS) -> None:
    library.inventory.issue_book("B001", "member2")
    html = member_client.post(
        "/member/reserve/B001",
        data={"csrf_token": token(member_client, "/member/books")},
        follow_redirects=True,
    ).get_data(as_text=True)
    assert "Reserved" in html


def test_domain_errors_become_friendly_messages(member_client: FlaskClient) -> None:
    html = member_client.post(
        "/member/return/B003",
        data={"csrf_token": token(member_client, "/member/books")},
        follow_redirects=True,
    ).get_data(as_text=True)
    assert "not found" in html.lower()
    assert "Traceback" not in html


@pytest.mark.parametrize(
    "path",
    [
        "/member/dashboard",
        "/member/books",
        "/member/my-books",
        "/member/recommendations",
        "/member/recommendations?strategy=genre",
        "/member/notifications",
        "/member/my-requests",
    ],
)
def test_member_pages_render(member_client: FlaskClient, path: str) -> None:
    assert member_client.get(path).status_code == 200


# --- librarian journeys -------------------------------------------------------------
@pytest.mark.parametrize(
    "path",
    [
        "/librarian/dashboard",
        "/librarian/books",
        "/librarian/book-management",
        "/librarian/issue-return",
        "/librarian/requests",
        "/librarian/overdue-members",
        "/librarian/reports",
        "/librarian/reports?type=inventory",
        "/librarian/reports?type=daily",
        "/librarian/reports?type=fine",
        "/librarian/reports?type=daily_issue",
        "/librarian/reports?type=daily_return",
    ],
)
def test_librarian_pages_render(librarian_client: FlaskClient, path: str) -> None:
    assert librarian_client.get(path).status_code == 200


def test_desk_issue_and_return(librarian_client: FlaskClient, clock: FixedClock) -> None:
    csrf = token(librarian_client, "/librarian/issue-return")
    html = librarian_client.post(
        "/librarian/issue-return",
        data={"action": "issue", "book_id": "B001", "member_id": "member1", "csrf_token": csrf},
        follow_redirects=True,
    ).get_data(as_text=True)
    assert "Issued, due" in html

    clock.advance(days=20)
    html = librarian_client.post(
        "/librarian/issue-return",
        data={"action": "return", "book_id": "B001", "member_id": "member1", "csrf_token": csrf},
        follow_redirects=True,
    ).get_data(as_text=True)
    assert "Fine: $30.00" in html


def test_add_book_validates_isbn(librarian_client: FlaskClient) -> None:
    csrf = token(librarian_client, "/librarian/book-management")
    html = librarian_client.post(
        "/librarian/book-management",
        data={
            "book_id": "B900",
            "title": "Bad ISBN",
            "author": "A",
            "isbn": "123",
            "genre": "Fiction",
            "year": "2024",
            "copies": "1",
            "csrf_token": csrf,
        },
        follow_redirects=True,
    ).get_data(as_text=True)
    assert "Invalid ISBN" in html


def test_add_book_succeeds(librarian_client: FlaskClient, library: SmartLMS) -> None:
    csrf = token(librarian_client, "/librarian/book-management")
    librarian_client.post(
        "/librarian/book-management",
        data={
            "book_id": "B900",
            "title": "Brand New",
            "author": "A. Uthor",
            "isbn": "9780306406157",
            "genre": "Programming",
            "year": "2024",
            "copies": "2",
            "csrf_token": csrf,
        },
        follow_redirects=True,
    )
    assert library.inventory.get_book("B900").title == "Brand New"


def test_approve_and_reject_requests(librarian_client: FlaskClient, library: SmartLMS) -> None:
    first = library.requests.create("B002", "member1")
    second = library.requests.create("B003", "member2")
    csrf = token(librarian_client, "/librarian/requests")

    html = librarian_client.post(
        f"/librarian/approve-request/{first.id}", data={"csrf_token": csrf}, follow_redirects=True
    ).get_data(as_text=True)
    assert "approved and book issued" in html.lower()

    html = librarian_client.post(
        f"/librarian/reject-request/{second.id}",
        data={"csrf_token": csrf, "reason": "reserved for a course"},
        follow_redirects=True,
    ).get_data(as_text=True)
    assert "rejected" in html.lower()


def test_delete_book_refuses_when_history_exists(
    librarian_client: FlaskClient, library: SmartLMS
) -> None:
    library.inventory.issue_book("B001", "member1")
    html = librarian_client.post(
        "/librarian/delete-book/B001",
        data={"csrf_token": token(librarian_client, "/librarian/books")},
        follow_redirects=True,
    ).get_data(as_text=True)
    assert "circulation history" in html


def test_theme_toggle_persists(member_client: FlaskClient, library: SmartLMS) -> None:
    member_client.post(
        "/toggle-theme",
        data={"csrf_token": token(member_client, "/member/dashboard")},
        follow_redirects=True,
    )
    assert library.auth.get_user("member1").theme_preference == "dark"


# --- forced password change ---------------------------------------------------------
def test_accounts_flagged_for_rotation_must_change_their_password(library: SmartLMS) -> None:
    """The flag scripts/migrate_passwords.py --reset-legacy sets."""
    from smartlms.interfaces.web import create_app
    from smartlms.seed import seed

    passwords = seed(library, force=True, random_passwords=True)
    flask_app = create_app(library, library.settings, TESTING=True)
    with flask_app.test_client() as client:
        html = login(client, "admin", passwords["admin"])
        assert "Choose a new password" in html or "change your password" in html.lower()
        # every other page bounces back until the password is changed
        assert "/change-password" in client.get("/librarian/dashboard").headers["Location"]
        client.post(
            "/change-password",
            data={
                "current_password": passwords["admin"],
                "new_password": "a-fresh-password",
                "csrf_token": token(client, "/change-password"),
            },
            follow_redirects=True,
        )
        assert client.get("/librarian/dashboard").status_code == 200


def test_error_page_for_unknown_routes(web_client: FlaskClient) -> None:
    response = web_client.get("/no-such-page")
    assert response.status_code == 404
    assert "Page not found" in response.get_data(as_text=True)
