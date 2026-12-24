# LocalAI-Hub v2.0（升级 1 · 多表关联数据库）：支持像 ChatGPT 一样的多会话管理！
#
# 💡 核心数据库设计（多表关联 / 1 对多关系）：
#   表 1：sessions（会话列表）—— id（主键）、title（会话标题）、created_at（创建时间）
#   表 2：messages（聊天消息）—— 新增 session_id 列，指向这条消息属于哪个会话！
#
#   sessions (id=1, title="FastAPI学习")  <─── 1 对 多 ───  messages (session_id=1, content="...")
#   sessions (id=2, title="期末复习计划") <─── 1 对 多 ───  messages (session_id=2, content="...")

from pathlib import Path
import sqlite3

DB_PATH = Path(__file__).resolve().parent / "local_ai_hub.db"


def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # 表 1：会话表（v2.0 新增）
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL DEFAULT '新对话',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # 表 2：消息表（新增 session_id 关联到 sessions.id）
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL DEFAULT 1,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            engine TEXT DEFAULT '',
            model TEXT DEFAULT '',
            ttft_ms INTEGER DEFAULT 0,
            elapsed_ms INTEGER DEFAULT 0,
            tokens_per_sec REAL DEFAULT 0.0
        )
    """)

    # 兼容老数据库自动迁移：如果旧的 messages 表里还没有 session_id 列，自动补上！
    cols = [row[1] for row in cursor.execute("PRAGMA table_info(messages)").fetchall()]
    if "session_id" not in cols:
        cursor.execute("ALTER TABLE messages ADD COLUMN session_id INTEGER NOT NULL DEFAULT 1")

    # 如果还没有任何会话，默认创建 1 号“默认对话”
    count = cursor.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
    if count == 0:
        cursor.execute("INSERT INTO sessions (title) VALUES (?)", ("默认对话",))

    conn.commit()
    conn.close()


# === 🌟 TODO 1（半脱拐！自己写出新建会话函数）：create_session(title="新对话") ===
# 需求：
#   1) 连接 DB_PATH，拿到 cursor
#   2) 执行 INSERT INTO sessions (title) VALUES (?)，参数传 (title,)（注意单元素元组必须加逗号！）
#   3) 用 new_id = cursor.lastrowid 拿到数据库刚分配的新会话 id
#   4) 别忘 conn.commit() 和 conn.close()，最后 return new_id！
def create_session(title="新对话"):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("INSERT INTO sessions (title) VALUES (?)", (title,))
    new_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return new_id




# === 🌟 TODO 2（半脱拐！自己写出查询全部会话函数）：list_sessions() ===
# 需求：
#   1) 连接 DB_PATH，执行 SELECT id, title, created_at FROM sessions ORDER BY id DESC（最新的排最上面！）
#   2) 用 cursor.fetchall() 取出全部行 rows，关闭连接 conn.close()
#   3) 把每行 r 转成字典 {"id": r[0], "title": r[1], "created_at": r[2]}，组装成列表并 return！
def list_sessions():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT id, title, created_at FROM sessions ORDER BY id DESC")
    rows = cursor.fetchall()
    conn.close()
    return [{"id": r[0], "title": r[1], "created_at": r[2]}for r in rows]




# === 🌟 TODO 3（半脱拐！多表联动删除）：delete_session(session_id) ===
# 需求：删除一个会话窗口时，必须同时删干净两张表里对应的数据！
#   1) 连接 DB_PATH，拿到 cursor
#   2) 先删该会话下的全部聊天消息：DELETE FROM messages WHERE session_id = ?（参数 (session_id,)）
#   3) 再删 sessions 表里的该会话：DELETE FROM sessions WHERE id = ?（参数 (session_id,)）
#   4) 别忘 conn.commit() 和 conn.close()！
def delete_session(session_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
    cursor.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
    conn.commit()
    conn.close()



def rename_session(session_id, title):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("UPDATE sessions SET title = ? WHERE id = ?", (title, session_id))
    conn.commit()
    conn.close()


def load_messages(session_id=1):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, session_id, role, content, engine, model, ttft_ms, elapsed_ms, tokens_per_sec
        FROM messages
        WHERE session_id = ?
        ORDER BY id ASC
        """,
        (session_id,),
    )
    rows = cursor.fetchall()
    conn.close()
    return [
        {
            "id": r[0],
            "session_id": r[1],
            "role": r[2],
            "content": r[3],
            "engine": r[4],
            "model": r[5],
            "ttft_ms": r[6],
            "elapsed_ms": r[7],
            "tokens_per_sec": r[8],
        }
        for r in rows
    ]


def save_message(
    role,
    content,
    engine="",
    model="",
    ttft_ms=0,
    elapsed_ms=0,
    tokens_per_sec=0.0,
    session_id=1,
):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO messages (session_id, role, content, engine, model, ttft_ms, elapsed_ms, tokens_per_sec)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (session_id, role, content, engine, model, ttft_ms, elapsed_ms, tokens_per_sec),
    )
    conn.commit()
    conn.close()


def clear_messages(session_id=None):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    if session_id is None:
        cursor.execute("DELETE FROM messages")
    else:
        cursor.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
    conn.commit()
    conn.close()


# === 写完上面 3 个 TODO 后，直接右键运行本文件自测！===
if __name__ == "__main__":
    init_db()
    sid = create_session("测试新窗口")
    print("刚创建的新会话 ID：", sid)
    print("当前所有会话：", list_sessions())

    save_message("user", "这条消息属于测试窗口", "local", "qwen2.5:7b", session_id=sid)
    print(f"会话 {sid} 里的消息：", load_messages(sid))

    delete_session(sid)
    print("删除测试窗口后的会话列表：", list_sessions())
    print(f"删除后会话 {sid} 残留消息数：", len(load_messages(sid)))
