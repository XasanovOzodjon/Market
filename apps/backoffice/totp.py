"""Pure-stdlib RFC 6238 TOTP (Google Authenticator / Authy mos)."""

import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote


def generate_totp_secret(length: int = 20) -> str:
    """Base32 TOTP maxfiy kalit yaratadi."""
    raw = secrets.token_bytes(length)
    return base64.b32encode(raw).decode("ascii").rstrip("=")


def _normalize_secret(secret: str) -> bytes:
    cleaned = (secret or "").strip().replace(" ", "").upper()
    padding = (-len(cleaned)) % 8
    return base64.b32decode(cleaned + ("=" * padding), casefold=True)


def get_totp_code(secret: str, for_time: int | None = None, step: int = 30, digits: int = 6) -> str:
    counter = int((time.time() if for_time is None else for_time) // step)
    key = _normalize_secret(secret)
    msg = struct.pack(">Q", counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code_int = (struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF) % (10**digits)
    return str(code_int).zfill(digits)


def verify_totp_code(
    secret: str,
    code: str,
    for_time: int | None = None,
    step: int = 30,
    digits: int = 6,
    window: int = 1,
) -> bool:
    code_clean = (code or "").strip().replace(" ", "")
    if not secret or not code_clean.isdigit() or len(code_clean) != digits:
        return False
    base_time = int(time.time() if for_time is None else for_time)
    for delta in range(-window, window + 1):
        expected = get_totp_code(secret, for_time=base_time + delta * step, step=step, digits=digits)
        if hmac.compare_digest(expected, code_clean):
            return True
    return False


def build_otpauth_uri(secret: str, account_name: str, issuer: str = "KeshbekMarket Admin") -> str:
    label = quote(f"{issuer}:{account_name}")
    issuer_q = quote(issuer)
    return f"otpauth://totp/{label}?secret={secret}&issuer={issuer_q}&algorithm=SHA1&digits=6&period=30"
