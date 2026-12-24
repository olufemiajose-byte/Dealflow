"""Encrypt connector credentials. Plaintext never lands in the database or API."""
from __future__ import annotations

import base64
import hashlib
import os
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from ..config import get_settings

_DEV_KEY_FILE = Path(__file__).resolve().parents[3] / ".connector_dev_key"


def _fernet() -> Fernet:
    raw = os.environ.get("CONNECTOR_SECRET") or get_settings().app_secret
    if not raw or raw == "change-me-in-production":
        if _DEV_KEY_FILE.exists():
            key = _DEV_KEY_FILE.read_bytes().strip()
        else:
            key = Fernet.generate_key()
            _DEV_KEY_FILE.write_bytes(key)
            try:
                os.chmod(_DEV_KEY_FILE, 0o600)
            except OSError:
                pass
        return Fernet(key)
    digest = hashlib.sha256(raw.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(payload: str) -> str:
    return _fernet().encrypt(payload.encode("utf-8")).decode("ascii")


def decrypt_secret(token: str) -> str:
    try:
        return _fernet().decrypt(token.encode("ascii")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("Stored credential could not be decrypted") from exc
