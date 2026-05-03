from datetime import datetime
from pathlib import Path
import sqlite3

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
LOG_DIR = PROJECT_ROOT / "data" / "logs"
DB_PATH = LOG_DIR / "message_history.sqlite3"


def init_db() -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS message_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                phone TEXT NOT NULL,
                recipient_name TEXT,
                message TEXT NOT NULL,
                status TEXT NOT NULL,
                error TEXT,
                dry_run INTEGER NOT NULL
            )
            """
        )
        connection.commit()


def log_message_result(
    phone: str,
    message: str,
    status: str,
    error: str | None = None,
    recipient_name: str | None = None,
    dry_run: bool = True,
) -> None:
    init_db()
    with sqlite3.connect(DB_PATH) as connection:
        connection.execute(
            """
            INSERT INTO message_logs (
                timestamp,
                phone,
                recipient_name,
                message,
                status,
                error,
                dry_run
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                datetime.now().isoformat(timespec="seconds"),
                phone,
                recipient_name,
                message,
                status,
                error,
                int(dry_run),
            ),
        )
        connection.commit()


def fetch_logs(limit: int = 500) -> pd.DataFrame:
    init_db()
    with sqlite3.connect(DB_PATH) as connection:
        return pd.read_sql_query(
            """
            SELECT
                timestamp,
                phone,
                recipient_name,
                status,
                error,
                dry_run,
                message
            FROM message_logs
            ORDER BY id DESC
            LIMIT ?
            """,
            connection,
            params=(limit,),
        )
