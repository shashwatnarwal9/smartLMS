"""Password hashing: salted PBKDF2-HMAC-SHA256, stdlib only.

Format stored in the database::

    pbkdf2_sha256$<iterations>$<salt_hex>$<hash_hex>

Why not plain SHA-256 (what this project used to do)? An unsalted single-round
hash is reversible by rainbow table and brute-forceable at billions of guesses
per second on a GPU; identical passwords also produce identical hashes, leaking
which accounts share one. PBKDF2 fixes both: a per-user random salt, and a work
factor that makes each guess expensive.

bcrypt/argon2 would be marginally better, but they are third-party; PBKDF2 is
in the standard library and is FIPS-approved, so it keeps the base install
dependency-free. See docs/DECISIONS.md.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets

ALGORITHM = "pbkdf2_sha256"
ITERATIONS = 240_000
SALT_BYTES = 16


def hash_password(password: str, *, iterations: int = ITERATIONS) -> str:
    """Hash ``password`` with a fresh random salt.

    Args:
        password: The plaintext password.
        iterations: PBKDF2 work factor.

    Returns:
        An encoded ``pbkdf2_sha256$iterations$salt$hash`` string.
    """
    if not password:
        raise ValueError("Password cannot be empty")
    salt = secrets.token_bytes(SALT_BYTES)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return f"{ALGORITHM}${iterations}${salt.hex()}${digest.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    """Check ``password`` against an encoded hash in constant time.

    Uses :func:`hmac.compare_digest` so the comparison takes the same time
    whether the first byte differs or only the last — a plain ``==`` leaks the
    length of the correct prefix through timing.

    Legacy support: a bare 64-character hex string is treated as the project's
    old unsalted SHA-256 format so existing accounts can still log in and be
    transparently upgraded (see ``scripts/migrate_passwords.py``).
    """
    if not password or not encoded:
        return False
    if is_legacy_hash(encoded):
        legacy = hashlib.sha256(password.encode("utf-8")).hexdigest()
        return hmac.compare_digest(legacy, encoded)
    try:
        algorithm, iterations, salt_hex, digest_hex = encoded.split("$")
        if algorithm != ALGORITHM:
            return False
        expected = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(iterations)
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(expected.hex(), digest_hex)


def is_legacy_hash(encoded: str) -> bool:
    """True when ``encoded`` is the old unsalted SHA-256 hex digest."""
    return len(encoded) == 64 and all(c in "0123456789abcdefABCDEF" for c in encoded)


def needs_rehash(encoded: str, *, iterations: int = ITERATIONS) -> bool:
    """True when a stored hash is legacy or below the current work factor."""
    if is_legacy_hash(encoded):
        return True
    parts = encoded.split("$")
    if len(parts) != 4 or parts[0] != ALGORITHM:
        return True
    try:
        return int(parts[1]) < iterations
    except ValueError:
        return True
