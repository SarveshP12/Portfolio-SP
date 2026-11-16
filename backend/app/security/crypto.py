"""Encryption at rest for GitHub credentials (Fernet: AES-128-CBC + HMAC-SHA256)."""

from __future__ import annotations

import hashlib
import secrets

from cryptography.fernet import Fernet, InvalidToken

from app.config import get_settings


class TokenCipherError(RuntimeError):
    pass


class TokenCipher:
    def __init__(self, key: str) -> None:
        if not key:
            raise TokenCipherError(
                "TOKEN_ENCRYPTION_KEY is not set. Generate one with: "
                'python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"'
            )
        try:
            self._fernet = Fernet(key.encode())
        except (ValueError, TypeError) as exc:
            raise TokenCipherError("TOKEN_ENCRYPTION_KEY is not a valid Fernet key.") from exc

    def encrypt(self, plaintext: str) -> bytes:
        return self._fernet.encrypt(plaintext.encode())

    def decrypt(self, ciphertext: bytes) -> str:
        try:
            return self._fernet.decrypt(bytes(ciphertext)).decode()
        except InvalidToken as exc:
            raise TokenCipherError("Stored credential could not be decrypted (key rotated or data corrupted).") from exc


def get_cipher() -> TokenCipher:
    return TokenCipher(get_settings().token_encryption_key)


def new_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()
