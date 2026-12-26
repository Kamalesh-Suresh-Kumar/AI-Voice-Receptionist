import hashlib
import hmac
import secrets


ALGORITHM = "pbkdf2_sha256"
ITERATIONS = 310_000
SALT_LENGTH = 16
HASH_LENGTH = 32


def hash_password(password: str) -> str:
    """Generate a PBKDF2-SHA256 password hash."""

    if not isinstance(password, str) or not password:
        raise ValueError("Password must be a non-empty string.")

    salt = secrets.token_bytes(SALT_LENGTH)

    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        ITERATIONS,
        dklen=HASH_LENGTH,
    )

    return (
        f"{ALGORITHM}${ITERATIONS}"
        f"${salt.hex()}${digest.hex()}"
    )


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a password against the existing PBKDF2 hash format."""

    if not isinstance(password, str) or not isinstance(stored_hash, str):
        return False

    try:
        algorithm, iterations_text, salt_hex, digest_hex = stored_hash.split("$")

        if algorithm != ALGORITHM:
            return False

        iterations = int(iterations_text)

        # Accept the existing 310,000-iteration hashes and
        # reasonable future iteration counts.
        if not 100_000 <= iterations <= 1_000_000:
            return False

        salt = bytes.fromhex(salt_hex)
        expected_digest = bytes.fromhex(digest_hex)

        if not 8 <= len(salt) <= 64:
            return False

        if len(expected_digest) != HASH_LENGTH:
            return False

        actual_digest = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            iterations,
            dklen=HASH_LENGTH,
        )

        return hmac.compare_digest(actual_digest, expected_digest)

    except (ValueError, TypeError, OverflowError):
        return False