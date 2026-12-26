import pytest

from backend.app.auth.password import (
    hash_password,
    verify_password,
)


def test_correct_password_is_verified():
    password = "DemoPassword@123"
    stored_hash = hash_password(password)

    assert verify_password(password, stored_hash) is True


def test_incorrect_password_is_rejected():
    stored_hash = hash_password("CorrectPassword@123")

    assert verify_password("WrongPassword@123", stored_hash) is False


def test_different_hashes_are_generated():
    password = "DemoPassword@123"

    hash_one = hash_password(password)
    hash_two = hash_password(password)

    assert hash_one != hash_two


def test_existing_seed_hash_format_is_supported():
    password = "DemoPassword@123"

    stored_hash = hash_password(password)

    algorithm, iterations, salt, digest = stored_hash.split("$")

    assert algorithm == "pbkdf2_sha256"
    assert iterations == "310000"
    assert verify_password(password, stored_hash)


@pytest.mark.parametrize(
    "invalid_hash",
    [
        "",
        "invalid",
        "bcrypt$123$abc$def",
        "pbkdf2_sha256$abc$salt$digest",
        "pbkdf2_sha256$310000$invalid$digest",
        "pbkdf2_sha256$310000$0011223344556677$abcd",
    ],
)
def test_malformed_hash_is_rejected(invalid_hash):
    assert verify_password("SomePassword123", invalid_hash) is False


def test_empty_password_is_rejected():
    with pytest.raises(ValueError):
        hash_password("")