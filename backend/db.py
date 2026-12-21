# LocalAI-Hub · 里程碑 2（模块 1）：SQLite 数据库封装（支持保存对话与每次推理测速指标）

from pathlib import Path
import sqlite3

DB_PATH = Path(__file__).resolve().parent / "local_ai_hub.db"


def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            engine TEXT DEFAULT '',
            model TEXT DEFAULT '',
            ttft_ms INTEGER DEFAULT 0,
            elapsed_ms INTEGER DEFAULT 0,
            tokens_per_sec REAL DEFAULT 0.0
        )
    """)
    conn.commit()
    conn.close()


def load_messages():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, role, content, engine, model, ttft_ms, elapsed_ms, tokens_per_sec
        FROM messages
        ORDER BY id ASC
    """)
    rows = cursor.fetchall()
    conn.close()
    return [
        {
            "id": r[0],
            "role": r[1],
            "content": r[2],
            "engine": r[3],
            "model": r[4],
            "ttft_ms": r[5],
            "elapsed_ms": r[6],
            "tokens_per_sec": r[7],
        }
        for r in rows
    ]


def save_message(role, content, engine="", model="", ttft_ms=0, elapsed_ms=0, tokens_per_sec=0.0):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO messages (role, content, engine, model, ttft_ms, elapsed_ms, tokens_per_sec)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (role, content, engine, model, ttft_ms, elapsed_ms, tokens_per_sec),
    )
    conn.commit()
    conn.close()


def clear_messages():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM messages")
    conn.commit()
    conn.close()
