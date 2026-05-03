from datetime import datetime
from pathlib import Path
import csv
import sqlite3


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


def fetch_logs(limit: int = 500) -> list[dict[str, object]]:
    init_db()
    with sqlite3.connect(DB_PATH) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            """
            SELECT
                timestamp,
                phone,
                recipient_name,
                message,
                status,
                error,
                dry_run
            FROM message_logs
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    return [dict(row) for row in rows]


def export_logs_to_csv(destination: str | Path, limit: int | None = None) -> int:
    init_db()
    query = """
        SELECT
            timestamp,
            phone,
            recipient_name,
            message,
            status,
            error,
            dry_run
        FROM message_logs
        ORDER BY id DESC
    """
    params: tuple[object, ...] = ()
    if limit is not None:
        query += " LIMIT ?"
        params = (limit,)

    with sqlite3.connect(DB_PATH) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(query, params).fetchall()

    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "timestamp",
        "phone",
        "recipient_name",
        "message",
        "status",
        "error",
        "dry_run",
    ]

    with destination.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(dict(row))

    return len(rows)
