"""Authentication and registration."""

from __future__ import annotations

import logging

from smartlms.domain.clock import Clock, SystemClock
from smartlms.domain.exceptions import (
    AuthenticationError,
    UserAlreadyExistsError,
    UserNotFoundError,
    ValidationError,
)
from smartlms.domain.user import HeadLibrarian, Librarian, Member, User
from smartlms.persistence.repository import UnitOfWork

logger = logging.getLogger(__name__)


class AuthService:
    """Logs users in and enrols new ones.

    Aggregation: the service *uses* a UnitOfWork it did not create and which
    outlives any single call — the collaborator is injected, not constructed
    here, which is what lets tests hand it an in-memory store.
    """

    def __init__(self, uow: UnitOfWork, clock: Clock | None = None) -> None:
        self._uow = uow
        self._clock = clock or SystemClock()

    def authenticate(self, user_id: str, password: str) -> User:
        """Verify credentials and return the user.

        Raises:
            AuthenticationError: whenever the id is unknown *or* the password
                is wrong. One error for both cases on purpose: a login form
                that says "no such user" tells an attacker which ids exist.
        """
        user = self._uow.users.get(user_id.strip())
        if user is None or not user.verify_password(password):
            logger.info("Failed login for %r", user_id)
            raise AuthenticationError(user_id)
        if user.password_needs_rehash():
            # Transparent upgrade: legacy SHA-256 hashes become PBKDF2 on the
            # first successful login, so no one has to reset their password.
            user.password = password
            with self._uow:
                self._uow.users.save(user)
            logger.info("Upgraded password hash for %r", user_id)
        logger.info("Successful login for %r (%s)", user_id, user.role)
        return user

    def register_member(
        self,
        user_id: str,
        name: str,
        email: str,
        password: str,
        membership_type: str = "Standard",
    ) -> Member:
        """Enrol a new member.

        Raises:
            UserAlreadyExistsError: the id is taken.
            ValidationError: a field failed validation.
        """
        self._require_available(user_id)
        member = Member(
            user_id=self._clean_id(user_id),
            name=name,
            email=email,
            membership_type=membership_type,
            created_at=self._clock.now(),
        )
        member.password = password
        with self._uow:
            self._uow.users.save(member)
        logger.info("Registered member %r", member.id)
        return member

    def register_librarian(
        self,
        user_id: str,
        name: str,
        email: str,
        password: str,
        employee_id: str = "",
        department: str = "General",
        head: bool = False,
    ) -> Librarian:
        """Enrol a new librarian (or head librarian)."""
        self._require_available(user_id)
        cls = HeadLibrarian if head else Librarian
        librarian = cls(
            user_id=self._clean_id(user_id),
            name=name,
            email=email,
            employee_id=employee_id,
            department=department,
            created_at=self._clock.now(),
        )
        librarian.password = password
        with self._uow:
            self._uow.users.save(librarian)
        logger.info("Registered %s %r", librarian.role, librarian.id)
        return librarian

    def change_password(self, user_id: str, old_password: str, new_password: str) -> None:
        """Change a password after re-verifying the old one."""
        user = self.authenticate(user_id, old_password)
        user.password = new_password
        with self._uow:
            self._uow.users.save(user)
        logger.info("Password changed for %r", user_id)

    def set_theme(self, user_id: str, theme: str) -> None:
        """Persist a user's light/dark preference."""
        user = self._uow.users.get(user_id)
        if user is None:
            raise UserNotFoundError(user_id)
        user.theme_preference = theme
        with self._uow:
            self._uow.users.save(user)

    def get_user(self, user_id: str) -> User:
        """Load a user.

        Raises:
            UserNotFoundError: no such user.
        """
        user = self._uow.users.get(user_id)
        if user is None:
            raise UserNotFoundError(user_id)
        return user

    def _require_available(self, user_id: str) -> None:
        cleaned = self._clean_id(user_id)
        if self._uow.users.get(cleaned) is not None:
            raise UserAlreadyExistsError(cleaned)

    @staticmethod
    def _clean_id(user_id: str) -> str:
        """Validate and normalise a user id.

        Ids end up in URLs and log lines, so they are restricted to a safe
        character set rather than accepting arbitrary input.
        """
        cleaned = user_id.strip()
        if not 3 <= len(cleaned) <= 32:
            raise ValidationError("user_id", "must be 3-32 characters")
        if not all(ch.isalnum() or ch in "._-" for ch in cleaned):
            raise ValidationError("user_id", "may contain letters, digits, dot, dash, underscore")
        return cleaned
