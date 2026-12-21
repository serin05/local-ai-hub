# LocalAI-Hub · 里程碑 3（M3）：本地语义向量 RAG 引擎（bge-m3 + 余弦相似度 + SQLite）
#
# 💡 为什么这是企业级 RAG（彻底碾压阶段 4 的“字面找相同字”）？
#   - 以前：资料写“电脑没电自动关机”，用户问“笔记本续航耗尽黑屏” -> 0 个字重合 -> 搜不到！
#   - 现在：本机 Ollama 跑开源向量模型 bge-m3，把每句话变成一条 1024 维的【语义数字坐标】，
#           意思相近的句子哪怕一个字都不重复，在空间里的夹角（余弦相似度）也会超级接近 1.0！
#           而且全程 100% 离线跑在你的 RTX 5060 上！

import io
import json
import math
import os
from pathlib import Path
import sqlite3

from pypdf import PdfReader
import requests

DB_PATH = Path(__file__).resolve().parent / "local_ai_hub.db"
OLLAMA_BASE = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
OLLAMA_EMBED_URL = f"{OLLAMA_BASE}/api/embed"
EMBED_MODEL = "bge-m3"


# === 🌟 TODO 1（只需 4 行！）：把任意一段中文交给本机 Ollama bge-m3，变成 1024 维语义向量 ===
# 提示：
#   1) 准备请求字典：payload = {"model": EMBED_MODEL, "input": text}
#   2) 发 POST 请求：res = requests.post(OLLAMA_EMBED_URL, json=payload, timeout=60)
#   3) 如果 res.status_code != 200，返回 None
#   4) 取出并返回第一条向量列表：return res.json()["embeddings"][0]
def get_embedding(text):
    # 请在下面写出 TODO 1（写完删掉 pass！）：
    payload = {"model": EMBED_MODEL, "input": text}
    res = requests.post(OLLAMA_EMBED_URL, json=payload, timeout=60)
    if res.status_code != 200:
        return None
    return res.json()["embeddings"][0]


# === 🌟 TODO 2（只需 6 行！）：亲手写出向量数据库的核心公式——余弦相似度 ===
# 数学原理：cos(A, B) = (A 与 B 的点积) / (A 的长度 * B 的长度)，结果在 -1 ~ 1 之间，越接近 1 越相似！
# 提示：
#   1) 点积（同位置两两相乘再求和）：
#      dot = sum(a * b for a, b in zip(vec_a, vec_b))
#   2) 向量 A 的长度（平方和开根号）：
#      norm_a = math.sqrt(sum(a * a for a in vec_a))
#   3) 向量 B 的长度：
#      norm_b = math.sqrt(sum(b * b for b in vec_b))
#   4) 防止除以 0：if norm_a == 0 or norm_b == 0: return 0.0
#   5) 返回：return dot / (norm_a * norm_b)
def cosine_similarity(vec_a, vec_b):
    # 请在下面写出 TODO 2（写完删掉 pass！）：
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


# === 下面为数据库与文档切片解析工具（看懂大意即可，写完 TODO 后我帮你逐块精讲！）===
def init_vector_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS vector_chunks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            content TEXT NOT NULL,
            embedding_json TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()


def extract_text(filename, raw_bytes):
    lower = filename.lower()
    if lower.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(raw_bytes))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages)
    for enc in ("utf-8", "gbk", "utf-8-sig"):
        try:
            return raw_bytes.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw_bytes.decode("utf-8", errors="ignore")


def split_text(text, chunk_size=300, overlap=50):
    clean = " ".join(text.split())
    if not clean:
        return []
    chunks = []
    start = 0
    step = max(chunk_size - overlap, 1)
    while start < len(clean):
        piece = clean[start : start + chunk_size].strip()
        if piece:
            chunks.append(piece)
        start += step
    return chunks


def add_document_chunks(filename, chunks):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    added = 0
    for content in chunks:
        vec = get_embedding(content)
        if not vec:
            continue
        cursor.execute(
            "INSERT INTO vector_chunks (filename, content, embedding_json) VALUES (?, ?, ?)",
            (filename, content, json.dumps(vec)),
        )
        added += 1
    conn.commit()
    conn.close()
    return added


def load_all_vector_chunks():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT id, filename, content, embedding_json FROM vector_chunks ORDER BY id ASC")
    rows = cursor.fetchall()
    conn.close()
    return [
        {"id": r[0], "filename": r[1], "content": r[2], "embedding": json.loads(r[3])}
        for r in rows
    ]


def clear_vector_docs():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM vector_chunks")
    conn.commit()
    conn.close()


def search_semantic_top_k(question, top_k=3, min_score=0.45):
    all_chunks = load_all_vector_chunks()
    if not all_chunks:
        return []
    q_vec = get_embedding(question)
    if not q_vec:
        return []

    scored = []
    for chunk in all_chunks:
        score = cosine_similarity(q_vec, chunk["embedding"])
        if score is not None and score >= min_score:
            scored.append({
                "filename": chunk["filename"],
                "content": chunk["content"],
                "score": round(score, 3),
            })
    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored[:top_k]


# === 见证语义向量奇迹的 5 秒小实验（写完 TODO 1 和 TODO 2 后直接右键运行本文件！）===
if __name__ == "__main__":
    s1 = "电脑没电自动关机了"
    s2 = "笔记本续航耗尽黑屏"     # 注意：和 s1 几乎 0 个相同的字，但意思几乎一模一样！
    s3 = "今天中午吃红烧牛肉面"   # 完全无关的一句话

    v1 = get_embedding(s1)
    v2 = get_embedding(s2)
    v3 = get_embedding(s3)

    print(f"向量维度：{len(v1)} 维（前 3 个坐标：{[round(x, 4) for x in v1[:3]]}）")
    print(f"『{s1}』 vs 『{s2}』语义相似度：{cosine_similarity(v1, v2):.3f}  <-- 0字重合却超高分！")
    print(f"『{s1}』 vs 『{s3}』语义相似度：{cosine_similarity(v1, v3):.3f}  <-- 无关句子分数很低！")
