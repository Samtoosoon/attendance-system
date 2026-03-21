from __future__ import annotations

import hashlib


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def session_hash(student_id: str, session_id: str, timestamp: str, salt: str) -> str:
    return sha256_text(f"{student_id}|{session_id}|{timestamp}|{salt}")
