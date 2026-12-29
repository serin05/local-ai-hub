# LocalAI-Hub · 里程碑 2（M2）：FastAPI 双引擎（本地 Ollama ⇄ 云端 DeepSeek）流式后端
# 启动命令（在 PyCharm 终端 Alt+F12 中运行）：
#   cd backend
#   uvicorn server:app --reload

import asyncio
import json
import os
import time
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
import httpx
from pydantic import BaseModel
import requests

from db import (
    init_db,
    create_session,
    list_sessions,
    delete_session,
    rename_session,
    load_messages,
    save_message,
    clear_messages,
)
from vector_rag import (
    EMBED_MODEL,
    init_vector_db,
    extract_text,
    split_text,
    add_document_chunks,
    load_all_vector_chunks,
    clear_vector_docs,
    search_semantic_top_k,
)
from agent_tools import AGENT_TOOLS, execute_tool

# 从项目根目录的 .env 安全加载配置（绝不硬编码密钥！）
ROOT_ENV = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(ROOT_ENV)

OLLAMA_BASE = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
OLLAMA_CHAT_URL = f"{OLLAMA_BASE}/v1/chat/completions"
DEFAULT_LOCAL_MODEL = os.getenv("DEFAULT_LOCAL_MODEL", "qwen2.5:7b")

DEEPSEEK_URL = "https://api.deepseek.com/chat/completions"
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")

app = FastAPI(title="LocalAI-Hub 双引擎全栈后端")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

init_db()
init_vector_db()


class ChatRequest(BaseModel):
    message: str
    engine: str = "local"              # "local"（本地 Ollama）或 "cloud"（云端 DeepSeek）
    model: str = DEFAULT_LOCAL_MODEL   # 本地可切换不同模型，云端固定 deepseek-chat
    use_rag: bool = True               # 是否开启本地语义向量知识库检索
    use_agent: bool = True             # v2.2：是否开启 AI Agent 自主工具调用
    session_id: int = 1                # v2.0：当前所属会话窗口 ID


class SessionCreate(BaseModel):
    title: str = "新对话"


# === 🌟 TODO 1（核心路由函数，只需 6～8 行！）：根据 engine 切换「本地显卡」还是「云端 API」===
# 原理：Ollama 和 DeepSeek 都兼容 OpenAI 协议，所以只需要切 3 个东西：(url, headers, model_name)！
# 需求：
#   - 如果 engine == "cloud"：
#       url = DEEPSEEK_URL
#       headers = {"Authorization": f"Bearer {DEEPSEEK_API_KEY}", "Content-Type": "application/json"}
#       return url, headers, "deepseek-chat"
#   - 否则（默认走本地 Ollama）：
#       url = OLLAMA_CHAT_URL
#       headers = {"Content-Type": "application/json"}
#       return url, headers, model
def get_engine_config(engine, model):
    # 请在下面写出 TODO 1（写完删掉 pass！）：
    if engine == "cloud":
        url = DEEPSEEK_URL
        headers = {"Authorization": f"Bearer {DEEPSEEK_API_KEY}", "Content-Type": "application/json"}
        return url, headers, "deepseek-chat"
    else:
        url = OLLAMA_CHAT_URL
        headers = {"Content-Type": "application/json"}
        return url, headers, model



# === 接口 1（v2.3 升级）：用 async def + httpx + asyncio.gather 并发检测系统状态！===
@app.get("/status")
async def get_status():
    t0 = time.time()
    local_models = []
    running_models = []
    ollama_online = False
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            r_tags, r_ps = await asyncio.gather(
                client.get(f"{OLLAMA_BASE}/api/tags"),
                client.get(f"{OLLAMA_BASE}/api/ps"),
            )
        if r_tags.status_code == 200:
            ollama_online = True
            local_models = [m["name"] for m in r_tags.json().get("models", [])]
        if r_ps.status_code == 200:
            running_models = [
                {"name": m["name"], "size_vram_mb": round(m.get("size_vram", 0) / 1048576)}
                for m in r_ps.json().get("models", [])
            ]
    except httpx.HTTPError:
        pass

    chat_models = [m for m in local_models if not m.startswith(EMBED_MODEL)]
    embed_ready = any(m.startswith(EMBED_MODEL) for m in local_models)

    return {
        "ollama_online": ollama_online,
        "local_models": chat_models,
        "embed_ready": embed_ready,
        "running_models": running_models,
        "cloud_ready": bool(DEEPSEEK_API_KEY and DEEPSEEK_API_KEY.startswith("sk-")),
        "check_ms": round((time.time() - t0) * 1000, 1),
    }


# === 接口 1.2（v2.0 新增）：多会话窗口管理（新建 / 列表 / 删除）===
@app.get("/sessions")
def get_sessions():
    sessions = list_sessions()
    if not sessions:
        create_session("默认对话")
        sessions = list_sessions()
    return {"sessions": sessions}


@app.post("/sessions")
def new_session(req: SessionCreate):
    new_id = create_session(req.title)
    return {"id": new_id, "title": req.title}


@app.delete("/sessions/{session_id}")
def remove_session(session_id: int):
    delete_session(session_id)
    sessions = list_sessions()
    if not sessions:
        create_session("默认对话")
        sessions = list_sessions()
    return {"success": True, "sessions": sessions}


# === 接口 1.5（M3 新增）：纯离线语义向量知识库管理（上传 / 状态 / 清空 / 检索测试）===
@app.post("/upload")
async def upload_doc(file: UploadFile = File(...)):
    raw_bytes = await file.read()
    text = extract_text(file.filename, raw_bytes)
    chunks = split_text(text)
    if not chunks:
        return {"success": False, "msg": "未能从文件中提取到有效文字"}
    added = add_document_chunks(file.filename, chunks)
    if added == 0:
        return {"success": False, "msg": "向量化失败：请检查 vector_rag.py 中的 get_embedding 是否已写好"}
    total = len(load_all_vector_chunks())
    return {
        "success": True,
        "filename": file.filename,
        "added_chunks": added,
        "total_chunks": total,
    }


@app.get("/docs_status")
def docs_status():
    all_chunks = load_all_vector_chunks()
    filenames = sorted({c["filename"] for c in all_chunks})
    return {"total_chunks": len(all_chunks), "files": filenames}


@app.delete("/docs")
def delete_docs():
    clear_vector_docs()
    return {"success": True, "msg": "向量知识库已清空"}


@app.get("/rag/search")
def test_rag_search(q: str, top_k: int = 3):
    hits = search_semantic_top_k(q, top_k=top_k)
    return {"query": q, "hits": hits}


# === 接口 2：双引擎流式对话 + 自动记录首字耗时(TTFT)与生成速度(tokens/s) ===
@app.post("/chat/stream")
def chat_stream(req: ChatRequest):
    url, headers, target_model = get_engine_config(req.engine, req.model)

    if req.engine == "cloud" and not DEEPSEEK_API_KEY:
        def err_gen():
            yield "⚠️ 云端 DeepSeek 未配置 DEEPSEEK_API_KEY，请在根目录 .env 中填写后再试。"
        return StreamingResponse(err_gen(), media_type="text/plain; charset=utf-8")

    db_rows = load_messages(req.session_id)
    is_first_message = len(db_rows) == 0

    def generate():
        start_t = time.time()
        first_token_t = None
        full_reply = ""
        chunk_count = 0
        completion_tokens = 0
        stream_needed = True

        # 构造基础历史消息
        history_msgs = [{"role": row["role"], "content": row["content"]} for row in db_rows[-10:]]

        try:
            # === v2.2 模式 A：Agentic RAG（由大模型自主决策是否调用时间 / 计算 / 向量库工具！）===
            if req.use_agent:
                active_tools = (
                    AGENT_TOOLS
                    if req.use_rag
                    else [t for t in AGENT_TOOLS if t["function"]["name"] != "search_knowledge_base"]
                )
                agent_sys = (
                    "你是一个可以调用本地工具的智能 AI Agent。"
                    "查当前日期时间请调用 get_current_time；精准数学计算请调用 calculate；"
                    "询问私有文档/资料/笔记内容时请调用 search_knowledge_base。"
                    "普通闲聊或通用常识无需调用工具，直接简洁回答。"
                )
                messages = [{"role": "system", "content": agent_sys}] + history_msgs + [
                    {"role": "user", "content": req.message}
                ]

                plan_payload = {
                    "model": target_model,
                    "messages": messages,
                    "tools": active_tools,
                    "stream": False,
                }
                plan_res = requests.post(url, headers=headers, json=plan_payload, timeout=120)
                if plan_res.status_code != 200:
                    yield f"⚠️ Agent 决策请求失败（{req.engine} / {target_model}），状态码：{plan_res.status_code}"
                    return

                plan_data = plan_res.json()
                ai_msg = plan_data["choices"][0]["message"]
                tool_calls = ai_msg.get("tool_calls") or []

                if not tool_calls:
                    # 无需工具：直接输出第 1 轮答案，不浪费二次请求！
                    direct_text = ai_msg.get("content") or ""
                    first_token_t = time.time()
                    completion_tokens = plan_data.get("usage", {}).get("completion_tokens", 0)
                    chunk_count = max(len(direct_text) // 2, 1)
                    full_reply = direct_text
                    yield direct_text
                    stream_needed = False
                else:
                    # 大模型决定调用本地工具！依次执行并把可视化徽章实时推送给前端
                    messages.append(ai_msg)
                    for call in tool_calls:
                        fn = call.get("function", {})
                        tool_name = fn.get("name", "")
                        raw_args = fn.get("arguments") or "{}"
                        try:
                            tool_args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
                        except json.JSONDecodeError:
                            tool_args = {}

                        args_preview = ", ".join(f"{k}={v}" for k, v in tool_args.items())
                        banner = f"> 🔧 **Agent 调用工具**：`{tool_name}({args_preview})`\n\n"
                        if first_token_t is None:
                            first_token_t = time.time()
                        full_reply += banner
                        yield banner

                        tool_result = execute_tool(tool_name, tool_args)
                        messages.append({
                            "role": "tool",
                            "tool_call_id": call.get("id", "call_0"),
                            "content": str(tool_result),
                        })
            else:
                # === 模式 B：传统直连模式（根据 use_rag 开关决定是否直接拼知识库上下文）===
                hits = search_semantic_top_k(req.message, top_k=3) if req.use_rag else []
                if hits:
                    system_prompt = "你是一个严谨的私有知识库助手，请优先依据【参考资料】回答，并在结尾注明参考来源文件名。"
                    context = "\n\n".join(
                        f"[来源:{h['filename']} | 语义相似度:{h['score']}] {h['content']}" for h in hits
                    )
                    user_prompt = f"【参考资料】\n{context}\n\n【用户问题】\n{req.message}"
                else:
                    system_prompt = "你是一个简洁、准确、乐于助人的 AI 助手。"
                    user_prompt = req.message
                messages = [{"role": "system", "content": system_prompt}] + history_msgs + [
                    {"role": "user", "content": user_prompt}
                ]

            if stream_needed:
                gen_stream_start = time.time()
                payload = {
                    "model": target_model,
                    "messages": messages,
                    "stream": True,
                    "stream_options": {"include_usage": True},
                }
                with requests.post(url, headers=headers, json=payload, stream=True, timeout=120) as res:
                    if res.status_code != 200:
                        yield f"⚠️ 引擎返回错误（{req.engine} / {target_model}），状态码：{res.status_code}"
                        return

                    stream_first_t = None
                    for raw_line in res.iter_lines(decode_unicode=False):
                        if not raw_line:
                            continue
                        line = raw_line.decode("utf-8", errors="ignore")
                        if not line.startswith("data: "):
                            continue
                        chunk_str = line[6:].strip()
                        if chunk_str == "[DONE]":
                            break
                        try:
                            chunk_data = json.loads(chunk_str)
                        except json.JSONDecodeError:
                            continue

                        usage = chunk_data.get("usage")
                        if usage and usage.get("completion_tokens"):
                            completion_tokens = usage["completion_tokens"]

                        choices = chunk_data.get("choices") or []
                        if not choices:
                            continue
                        piece = choices[0].get("delta", {}).get("content") or ""
                        if piece:
                            now_t = time.time()
                            if first_token_t is None:
                                first_token_t = now_t
                            if stream_first_t is None:
                                stream_first_t = now_t
                            chunk_count += 1
                            full_reply += piece
                            yield piece
                gen_sec = max(time.time() - (stream_first_t or gen_stream_start), 0.01)
            else:
                gen_sec = max(time.time() - start_t, 0.01)

            if full_reply:
                total_sec = max(time.time() - start_t, 0.01)
                ttft_ms = int(((first_token_t or time.time()) - start_t) * 1000)
                elapsed_ms = int(total_sec * 1000)
                used_tokens = completion_tokens or chunk_count
                tps = round(used_tokens / gen_sec, 1)

                save_message("user", req.message, req.engine, target_model, session_id=req.session_id)
                save_message(
                    "assistant",
                    full_reply,
                    req.engine,
                    target_model,
                    ttft_ms,
                    elapsed_ms,
                    tps,
                    session_id=req.session_id,
                )
                # 如果是新窗口的第 1 句对话，像 ChatGPT 一样自动用首句作为会话标题！
                if is_first_message:
                    auto_title = req.message.strip()[:16] or "新对话"
                    rename_session(req.session_id, auto_title)

        except requests.RequestException:
            yield f"\n⚠️ 无法连接到 {req.engine} 引擎（请检查本地 Ollama 是否运行或网络连接）。"

    return StreamingResponse(generate(), media_type="text/plain; charset=utf-8")


# === 接口 3：按会话查询 & 清空历史记录（每条自带 engine / model / ttft_ms / tokens_per_sec！）===
@app.get("/history")
def history(session_id: int = 1):
    rows = load_messages(session_id)
    return {"session_id": session_id, "count": len(rows), "messages": rows}


@app.delete("/history")
def delete_history(session_id: int = 1):
    clear_messages(session_id)
    return {"success": True, "msg": "当前会话记录已清空"}
