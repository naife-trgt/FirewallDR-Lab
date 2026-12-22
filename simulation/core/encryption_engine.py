import os

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC


MAGIC = b"FDRSIM01"

SALT_SIZE = 16
NONCE_SIZE = 12
KEY_SIZE = 32
ITERATIONS = 600_000

MAX_PAYLOAD = 5 * 1024 * 1024


def derive_key(password, salt):

    if not isinstance(password, str):
        raise ValueError("Password must be a string")

    if not 16 <= len(password) <= 1024:
        raise ValueError(
            "Password must contain 16-1024 characters"
        )

    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=KEY_SIZE,
        salt=salt,
        iterations=ITERATIONS,
    )

    return kdf.derive(password.encode("utf-8"))


def encrypt_data(data, password):

    if not isinstance(data, bytes):
        raise TypeError("Data must be bytes")

    if not 0 < len(data) <= MAX_PAYLOAD:
        raise ValueError("Invalid payload size")

    salt = os.urandom(SALT_SIZE)
    nonce = os.urandom(NONCE_SIZE)

    key = derive_key(password, salt)

    header = MAGIC + salt + nonce

    ciphertext = AESGCM(key).encrypt(
        nonce,
        data,
        header,
    )

    return header + ciphertext


def decrypt_data(payload, password):

    if not isinstance(payload, bytes):
        raise TypeError("Payload must be bytes")

    header_size = len(MAGIC) + SALT_SIZE + NONCE_SIZE

    if not header_size + 16 < len(payload) <= (
        header_size + MAX_PAYLOAD + 16
    ):
        raise ValueError("Invalid encrypted payload size")

    if not payload.startswith(MAGIC):
        raise ValueError("Invalid backup format")

    offset = len(MAGIC)

    salt = payload[offset:offset + SALT_SIZE]

    offset += SALT_SIZE

    nonce = payload[offset:offset + NONCE_SIZE]

    header = payload[:header_size]
    ciphertext = payload[header_size:]

    key = derive_key(password, salt)

    return AESGCM(key).decrypt(
        nonce,
        ciphertext,
        header,
    )