from hashlib import sha256
from secrets import token_urlsafe

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from cryptography.fernet import Fernet

_password_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _password_hasher.hash(password)


def verify_password_hash(hashed_password: str, password: str) -> bool:
    try:
        _password_hasher.verify(hashed_password, password)
    except VerifyMismatchError, InvalidHashError, VerificationError:
        return False

    return True


def generate_session_token(nbytes: int = 32) -> str:
    return token_urlsafe(nbytes)


def hash_session_token(token: str) -> str:
    return sha256(token.encode("utf-8")).hexdigest()


def fernet_encrypt(plaintext: str, key: str) -> str:
    f = Fernet(key.encode("utf-8"))
    plaintext_bytes = plaintext.encode("utf-8")

    return f.encrypt(plaintext_bytes).decode("utf-8")


def fernet_decrypt(ciphertext: str, key: str) -> str:
    f = Fernet(key.encode("utf-8"))
    ciphertext_bytes = ciphertext.encode("utf-8")

    return f.decrypt(ciphertext_bytes).decode("utf-8")
