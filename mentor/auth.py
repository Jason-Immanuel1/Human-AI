"""Demo accounts: SQLite file with salted PBKDF2 password hashes.

Not production auth. On Streamlit Community Cloud the file is wiped on redeploy.
"""

import datetime as dt
import hashlib
import hmac
import json
import os
import re
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "users.db"
_ITERATIONS = 200_000
_USERNAME_RE = re.compile(r"^[a-z0-9_.-]{3,30}$")


class AuthError(Exception):
    pass


def _conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS users ("
        " username TEXT PRIMARY KEY, salt BLOB NOT NULL, pw_hash BLOB NOT NULL,"
        " data TEXT NOT NULL DEFAULT '{}', created TEXT NOT NULL)"
    )
    return conn


def _hash(password: str, salt: bytes) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, _ITERATIONS)


def normalise(username: str) -> str:
    return username.strip().lower()


def create_user(username: str, password: str) -> str:
    username = normalise(username)
    if not _USERNAME_RE.match(username):
        raise AuthError("Username must be 3-30 characters: letters, numbers, '.', '_' or '-'.")
    if len(password) < 6:
        raise AuthError("Password must be at least 6 characters.")
    salt = os.urandom(16)
    with _conn() as conn:
        try:
            conn.execute(
                "INSERT INTO users (username, salt, pw_hash, created) VALUES (?, ?, ?, ?)",
                (username, salt, _hash(password, salt), dt.datetime.now().isoformat()),
            )
        except sqlite3.IntegrityError as exc:
            raise AuthError("That username is taken. Try another, or sign in.") from exc
    return username


def verify(username: str, password: str) -> str:
    username = normalise(username)
    with _conn() as conn:
        row = conn.execute("SELECT salt, pw_hash FROM users WHERE username = ?", (username,)).fetchone()
    if not row or not hmac.compare_digest(_hash(password, row[0]), row[1]):
        raise AuthError("Wrong username or password.")
    return username


def load_data(username: str) -> dict:
    with _conn() as conn:
        row = conn.execute("SELECT data FROM users WHERE username = ?", (username,)).fetchone()
    return json.loads(row[0]) if row else {}


def save_data(username: str, data: dict) -> None:
    with _conn() as conn:
        conn.execute("UPDATE users SET data = ? WHERE username = ?", (json.dumps(data), username))
