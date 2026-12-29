# ⚡ LocalAI-Hub — 本地隐私大模型 & 云端双引擎全栈工作台

一个基于 **Ollama（本地 GPU 推理）+ FastAPI + SQLite 向量库 + React 19 (Vite + Tailwind CSS) + Docker** 构建的全栈 AI 对话与知识库工作台。

支持 **100% 断网离线对话**、**本地 GPU ⇄ 云端 DeepSeek 一键切换**、**实时首字延迟（TTFT）与吐字速度（tokens/s）监控**，以及基于开源中文向量模型 **`bge-m3`** + 手写余弦相似度的 **纯离线语义向量 RAG 知识库**。

## 🖼️ 界面预览

![LocalAI-Hub 界面演示](docs/demo.jpg)

---

## ✨ 核心亮点

- **🤖 离线 Agentic RAG（v2.2 新增）**：为本地 `qwen2.5:7b` 与云端 DeepSeek 统一接入原生 OpenAI Function Calling 工具调用，由大模型自主决策调用本机时间、**安全 AST 数学计算器**（免疫 `eval` 注入）及 **`bge-m3` 语义向量知识库**，工具调用过程以 Markdown 引用徽章实时可视化流式展示。
- **💬 多会话窗口管理（v2.0 新增）**：基于 SQLite 双表关联（`sessions` + `messages`）与无损自动迁移，支持像 ChatGPT 一样新建/切换/多表联动删除多个独立记忆窗口，首句提问自动生成会话标题。
- **🖥️ 本地 GPU ⇄ ☁️ 云端 API 双引擎热切换**：统一 OpenAI 流式协议路由，无需改代码即可在本地 Ollama（免费、隐私、断网可用）与云端 DeepSeek 之间一键切换并同台对比。
- **📊 实时推理性能监控 & 异步并发巡检（v2.3 升级）**：后端流式解析时精准记录每条回复的 **首字延迟（TTFT）**、**总耗时** 与 **生成速度（tokens/s）** 写入 SQLite；`/status` 接口基于 **`async def` + `httpx.AsyncClient` + `asyncio.gather`** 并发检测本地模型清单与显存热驻留状态（VRAM MB）。
- **🧠 真·纯离线语义向量 RAG 知识库**：
  - 使用本地 **`bge-m3`**（1024 维，仅占 ~363 MB 显存）将上传的 `.pdf` / `.txt` / `.md` 切片向量化存入 SQLite；
  - 纯 Python 实现**余弦相似度检索（Cosine Similarity）**与动态相似度阈值过滤（`min_score=0.45`），即使问题与文档 **0 字重合** 也能按语义精准召回并附带来源文件引用。
- **⚛️ 现代工程化前端 & 🐳 容器化部署**：React 19 + Vite 6 + Tailwind CSS v4 暗黑工作台，集成 `react-markdown` + `remark-gfm` 支持标题、列表、表格与深色代码块实时渲染；内置 `Dockerfile` 与 `docker-compose.yml` 一键容器编排。

---

## 🔥 实测基准（RTX 5060 Laptop 8GB VRAM）

| 推理引擎 | 模型 | 运行位置 | 显存占用 | 实测吐字速度 |
| --- | --- | --- | --- | --- |
| 🟢 **本地离线（Ollama）** | `qwen2.5:7b` (Q4_K_M) | 100% GPU (CUDA) | ~4.7 GB | **~70 tokens/s** |
| 🟢 **本地语义向量（Ollama）** | `bge-m3` (Q8_0) | 100% GPU (CUDA) | ~363 MB | 毫秒级 1024 维编码 |
| 🔵 **云端 API（DeepSeek）** | `deepseek-chat` | Cloud API | 0 MB | **~162 tokens/s** |

---

## 🏗️ 系统架构

```text
React 19 + Vite + Tailwind 工作台 (frontend/，开发 5173 / Docker 8080)
    │  引擎切换 / 显存监控 / 语义 RAG 开关 / 流式接收 / 测速勋章展示
    ▼  HTTP + JSON / Streaming SSE
FastAPI 双引擎后端 (backend/server.py，端口 8000)
    ├── GET/POST/DELETE /sessions ──► 多会话窗口管理（自动迁移 + 多表联动删除 + 首句自动命名）
    ├── GET    /status       ──► 检测本机 Ollama 模型、热驻留显存与云端 Key 状态
    ├── POST   /upload       ──► pypdf 提取 → 滑窗切片 → bge-m3 向量化入 SQLite
    ├── GET    /rag/search   ──► 1024 维余弦相似度 Top-K 语义召回调试
    ├── POST   /chat/stream  ──► Agentic RAG 双轮决策（时间/AST计算/bge-m3检索）→ 双引擎流式输出 → 落盘测速指标
    └── GET/DELETE /history  ──► 对话历史与性能指标持久化管理
    │                                          │
    ▼                                          ▼
SQLite (local_ai_hub.db)           双推理引擎（本地 / 云端）
  ├── messages（对话+TTFT/TPS）     ├── 本机 Ollama (qwen2.5:7b + bge-m3)
  └── vector_chunks（1024维向量）   └── 云端 DeepSeek Chat API（可选）
```

---

## 🚀 快速启动

### 1. 准备本地 Ollama 模型
安装 [Ollama](https://ollama.com/) 后拉取对话模型与中文向量模型：
```bash
ollama pull qwen2.5:7b
ollama pull bge-m3
```

### 2. 配置环境变量
复制 `.env.example` 为 `.env`（如仅使用纯离线本地模式，可不填 `DEEPSEEK_API_KEY`）：
```env
OLLAMA_BASE_URL=http://127.0.0.1:11434
DEFAULT_LOCAL_MODEL=qwen2.5:7b
DEEPSEEK_API_KEY=sk-可选_如需对比云端模式请填这里
```

### 3. 启动后端（端口 8000）
```bash
pip install -r requirements.txt
cd backend
uvicorn server:app --reload
```

### 4. 启动 React 前端（端口 5173）
```bash
cd frontend
npm install
npm run dev
```
打开浏览器访问 `http://localhost:5173` 即可体验！

### 🐳 或使用 Docker Compose 一键启动
```bash
docker compose up -d --build
```
访问 `http://localhost:8080` 即可使用（后端容器通过 `host.docker.internal:11434` 自动连接宿主机 GPU 上的 Ollama）。

---

## 📂 项目目录

```text
local-ai-hub/
├── backend/
│   ├── server.py          # FastAPI 双引擎路由、Agentic RAG 流式循环与测速遥测
│   ├── agent_tools.py     # 本地 Agent 工具集（时间 / 安全 AST 计算器 / 向量知识库检索工具）
│   ├── vector_rag.py      # bge-m3 本地向量化、手写余弦相似度与 SQLite 向量库
│   ├── db.py              # 对话与推理性能指标（TTFT / TPS）持久化封装
│   └── m1_local_test.py   # 独立 Python 本地推理测速脚本
├── frontend/
│   ├── src/App.jsx        # React 双引擎控制台、显存监控与语义知识库界面
│   ├── package.json
│   └── vite.config.js
├── Dockerfile.backend
├── Dockerfile.frontend
├── docker-compose.yml
├── requirements.txt
├── .env.example
├── .dockerignore
└── .gitignore
```
