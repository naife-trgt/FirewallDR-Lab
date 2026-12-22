import pytest
from cryptography.exceptions import InvalidTag

from simulation.core.encryption_engine import MAGIC, decrypt_data, encrypt_data


def test_round_trip_and_distinct_envelopes(password):
    first = encrypt_data(b"synthetic XML", password)
    second = encrypt_data(b"synthetic XML", password)
    assert first.startswith(MAGIC)
    assert first != second
    assert decrypt_data(first, password) == decrypt_data(second, password) == b"synthetic XML"


def test_wrong_password_rejected(password):
    with pytest.raises(InvalidTag):
        decrypt_data(encrypt_data(b"synthetic", password), "another-synthetic-passphrase")


def test_damaged_ciphertext_rejected(password):
    encrypted = encrypt_data(b"synthetic", password)
    corrupted = encrypted[:-1] + bytes([encrypted[-1] ^ 1])
    with pytest.raises(InvalidTag):
        decrypt_data(corrupted, password)


@pytest.mark.parametrize("value", ["short", "", "a" * 1025, None])
def test_invalid_password(value):
    with pytest.raises(ValueError):
        encrypt_data(b"synthetic", value)


def test_invalid_formats(password):
    with pytest.raises(TypeError):
        encrypt_data("not bytes", password)
    with pytest.raises(ValueError):
        encrypt_data(b"", password)
    for payload in (b"too short", b"x" * 60):
        with pytest.raises(ValueError):
            decrypt_data(payload, password)

