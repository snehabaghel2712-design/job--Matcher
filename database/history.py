"""Small SQLite store for non-sensitive analysis summaries."""
import sqlite3
from pathlib import Path

DATABASE_PATH = Path(__file__).resolve().parent / "job_matcher.db"


def _connect():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database():
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with _connect() as connection:
        connection.execute(
            """CREATE TABLE IF NOT EXISTS analyses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                target_role TEXT NOT NULL,
                overall_score INTEGER NOT NULL,
                skills_found INTEGER NOT NULL,
                skill_gaps INTEGER NOT NULL
            )"""
        )


def save_analysis(role, score, skill_count, gap_count):
    with _connect() as connection:
        connection.execute(
            "INSERT INTO analyses (target_role, overall_score, skills_found, skill_gaps) VALUES (?, ?, ?, ?)",
            (role[:120], int(score), int(skill_count), int(gap_count)),
        )


def recent_analyses(limit=10):
    with _connect() as connection:
        rows = connection.execute(
            "SELECT id, created_at, target_role, overall_score, skills_found, skill_gaps "
            "FROM analyses ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]
