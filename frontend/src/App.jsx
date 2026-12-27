// LocalAI-Hub · 里程碑 4（M4）：React + Vite + Tailwind 双引擎测速 & 纯离线语义 RAG 工作台
// 整个前端工程只需要看并编辑这 1 个文件！
// 写完 2 个小 TODO（共 7 行）后，我会把整份 App.jsx 逐块给你讲透！

import { useState, useEffect, useRef } from "react";
// === 🌟 v2.1 TODO 1（2 行！）：导入刚装好的两个 Markdown 组件库 ===
//   import ReactMarkdown from "react-markdown";
//   import remarkGfm from "remark-gfm";
// 请在下面写出 2 行 import：
import ReactMarkdown from "react-markdown" ;
import remarkGfm from "remark-gfm";


const API_BASE = import.meta.env.VITE_API_BASE || "http://127.0.0.1:8000";

export default function App() {
  // === 基础聊天与系统状态（已帮你写好）===
  const [sessions, setSessions] = useState([]);
  const [activeSessionId, setActiveSessionId] = useState(1);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [uploadMsg, setUploadMsg] = useState("");
  const [docsInfo, setDocsInfo] = useState({ total_chunks: 0, files: [] });
  const [status, setStatus] = useState({
    ollama_online: false,
    local_models: [],
    embed_ready: false,
    running_models: [],
    cloud_ready: false,
  });

  // === 🌟 TODO 1（只需 3 行！）：用 useState 定义 3 个工作台切换状态 ===
  // 提示（记得填好初始值！）：
  //   1) engine：当前推理引擎，默认 "local"（可选 "local" 或 "cloud"）
  //      写法：const [engine, setEngine] = useState("local");
  //   2) selectedModel：当前选中的本地模型，默认 "qwen2.5:7b"
  //      写法：const [selectedModel, setSelectedModel] = useState("qwen2.5:7b");
  //   3) useRag：是否启用本地 bge-m3 语义向量知识库，默认 true
  //      写法：const [useRag, setUseRag] = useState(true);
  // 请在下面写出 TODO 1：
  const [engine, setEngine] = useState("local")
  const [selectedModel, setSelectedModel] = useState("qwen2.5:7b")
  const [useRag, setUseRag] = useState(true)
  const [useAgent, setUseAgent] = useState(true)



  const bottomRef = useRef(null);

  // 页面一打开自动拉取：引擎状态 + 会话列表 + 向量知识库状态
  useEffect(() => {
    loadStatus();
    initSessions();
    loadDocsStatus();
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function loadStatus() {
    try {
      const res = await fetch(`${API_BASE}/status`);
      const data = await res.json();
      setStatus(data);
      if (data.local_models?.length > 0 && !data.local_models.includes(selectedModel)) {
        setSelectedModel(data.local_models[0]);
      }
    } catch {
      setUploadMsg("⚠️ 连不上 FastAPI 后端（端口 8000），请确认后端已启动");
    }
  }

  async function initSessions() {
    try {
      const res = await fetch(`${API_BASE}/sessions`);
      const data = await res.json();
      const list = data.sessions || [];
      setSessions(list);
      if (list.length > 0) {
        setActiveSessionId(list[0].id);
        loadHistory(list[0].id);
      }
    } catch {
      // 错误提示已在 loadStatus 中展示
    }
  }

  async function loadSessions() {
    try {
      const res = await fetch(`${API_BASE}/sessions`);
      const data = await res.json();
      setSessions(data.sessions || []);
    } catch {
      // 忽略
    }
  }

  async function handleNewSession() {
    if (loading) return;
    const res = await fetch(`${API_BASE}/sessions`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title: "新对话" }),
    });
    const data = await res.json();
    await loadSessions();
    setActiveSessionId(data.id);
    setMessages([]);
  }

  function handleSelectSession(sid) {
    if (loading || sid === activeSessionId) return;
    setActiveSessionId(sid);
    loadHistory(sid);
  }

  async function handleDeleteSession(e, sid) {
    e.stopPropagation();
    if (loading) return;
    const res = await fetch(`${API_BASE}/sessions/${sid}`, { method: "DELETE" });
    const data = await res.json();
    const list = data.sessions || [];
    setSessions(list);
    if (sid === activeSessionId && list.length > 0) {
      setActiveSessionId(list[0].id);
      loadHistory(list[0].id);
    }
  }

  async function loadHistory(sid = activeSessionId) {
    try {
      const res = await fetch(`${API_BASE}/history?session_id=${sid}`);
      const data = await res.json();
      setMessages(data.messages || []);
    } catch {
      // 错误提示已在 loadStatus 中展示
    }
  }

  async function loadDocsStatus() {
    try {
      const res = await fetch(`${API_BASE}/docs_status`);
      const data = await res.json();
      setDocsInfo(data);
    } catch {
      // 忽略
    }
  }

  async function handleUpload(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploadMsg("正在离线切片并用 bge-m3 算向量...");
    const formData = new FormData();
    formData.append("file", file);
    try {
      const res = await fetch(`${API_BASE}/upload`, { method: "POST", body: formData });
      const data = await res.json();
      setUploadMsg(
        data.success
          ? `✅ 已向量化导入 ${data.filename}（新增 ${data.added_chunks} 段）`
          : `❌ ${data.msg}`
      );
      loadDocsStatus();
      loadStatus();
    } catch {
      setUploadMsg("❌ 上传失败，请检查后端是否在线");
    }
    e.target.value = "";
  }

  async function handleClearDocs() {
    await fetch(`${API_BASE}/docs`, { method: "DELETE" });
    setUploadMsg("🗑️ 向量知识库已清空");
    loadDocsStatus();
  }

  async function handleClearHistory() {
    await fetch(`${API_BASE}/history?session_id=${activeSessionId}`, { method: "DELETE" });
    setMessages([]);
  }

  async function handleSend() {
    const text = input.trim();
    if (!text || loading) return;

    setInput("");
    setLoading(true);

    const activeModel = engine === "cloud" ? "deepseek-chat" : selectedModel;

    setMessages((prev) => [
      ...prev,
      { role: "user", content: text, engine, model: activeModel },
      { role: "assistant", content: "", engine, model: activeModel, ttft_ms: 0, elapsed_ms: 0, tokens_per_sec: 0 },
    ]);

    try {
      // === 🌟 TODO 2（只需 4～6 行！）：把当前问题与 3 个工作台状态打包成 JSON 发给后端 ===
      // 对应后端 server.py 的 ChatRequest 模具字段：message、engine、model、use_rag
      // 提示：把下面 reqBody 对象补全：
      //   const reqBody = {
      //     message: text,
      //     engine: engine,
      //     model: selectedModel,
      //     use_rag: useRag,
      //   };
      // 请在下面写出 TODO 2：
      const reqBody = {
        message: text,
        engine: engine,
        model: selectedModel,
        use_rag: useRag,
        use_agent: useAgent,
        session_id: activeSessionId,
      };

      const res = await fetch(`${API_BASE}/chat/stream`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(reqBody),
      });

      const reader = res.body.getReader();
      const decoder = new TextDecoder("utf-8");
      let aiText = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        aiText += decoder.decode(value, { stream: true });
        const latestText = aiText;
        setMessages((prev) => {
          const updated = [...prev];
          updated[updated.length - 1] = {
            ...updated[updated.length - 1],
            content: latestText,
          };
          return updated;
        });
      }

      // 流式结束后，拉取当前会话最新记录（测速勋章）、刷新侧边栏自动标题与显存状态
      await loadHistory(activeSessionId);
      await loadSessions();
      await loadStatus();
    } catch {
      setMessages((prev) => {
        const updated = [...prev];
        updated[updated.length - 1] = {
          ...updated[updated.length - 1],
          content: "⚠️ 请求后端失败，请确认 FastAPI（8000）与 Ollama（11434）正常运行。",
        };
        return updated;
      });
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex h-screen bg-slate-950 text-slate-100">
      {/* 左侧控制台：双引擎切换 + 显卡状态 + 本地语义 RAG 知识库 */}
      <aside className="w-80 border-r border-slate-800 bg-slate-900/80 p-5 flex flex-col gap-4 overflow-y-auto">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-lg font-bold text-white tracking-tight">⚡ LocalAI-Hub</h1>
            <p className="text-xs text-slate-400 mt-0.5">本地 GPU & 云端双引擎工作台</p>
          </div>
          <button
            onClick={loadStatus}
            title="刷新引擎与显存状态"
            className="rounded-lg border border-slate-700 px-2.5 py-1 text-xs text-slate-300 hover:bg-slate-800 cursor-pointer"
          >
            刷新
          </button>
        </div>

        {/* 0. v2.0 多会话窗口管理（新建 / 切换 / 删除） */}
        <div className="space-y-2 border-b border-slate-800 pb-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-400">💬 对话窗口</span>
            <button
              onClick={handleNewSession}
              disabled={loading}
              className="rounded-lg bg-emerald-600/90 px-2.5 py-1 text-xs font-medium text-white hover:bg-emerald-500 disabled:opacity-50 cursor-pointer"
            >
              + 新建对话
            </button>
          </div>
          <div className="max-h-36 overflow-y-auto space-y-1 pr-0.5">
            {sessions.map((s) => (
              <div
                key={s.id}
                onClick={() => handleSelectSession(s.id)}
                className={`group flex items-center justify-between rounded-lg px-2.5 py-1.5 text-xs cursor-pointer transition ${
                  s.id === activeSessionId
                    ? "bg-slate-800 text-white border border-slate-700"
                    : "text-slate-400 hover:bg-slate-800/50 hover:text-slate-200"
                }`}
              >
                <span className="truncate flex-1">{s.title}</span>
                <button
                  onClick={(e) => handleDeleteSession(e, s.id)}
                  title="删除该会话"
                  className="ml-2 text-slate-500 hover:text-rose-400 opacity-0 group-hover:opacity-100 transition cursor-pointer"
                >
                  ×
                </button>
              </div>
            ))}
          </div>
        </div>

        {/* 1. 双引擎实时状态灯 */}
        <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-3 space-y-2 text-xs">
          <div className="flex items-center justify-between">
            <span className="text-slate-400">本地 Ollama (RTX GPU)</span>
            <span className={status.ollama_online ? "text-emerald-400 font-medium" : "text-rose-400"}>
              {status.ollama_online ? "● 在线" : "● 离线"}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-slate-400">本地向量 (bge-m3)</span>
            <span className={status.embed_ready ? "text-emerald-400 font-medium" : "text-amber-400"}>
              {status.embed_ready ? "● 就绪 (1024维)" : "● 未安装"}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-slate-400">云端 DeepSeek API</span>
            <span className={status.cloud_ready ? "text-sky-400 font-medium" : "text-slate-500"}>
              {status.cloud_ready ? "● 已配置" : "● 未配置"}
            </span>
          </div>
          {status.running_models?.length > 0 && (
            <div className="pt-1.5 border-t border-slate-800 text-[11px] text-slate-400">
              显存热驻留：
              {status.running_models.map((m) => (
                <div key={m.name} className="text-emerald-300/90 mt-0.5">
                  🔥 {m.name} ({m.size_vram_mb} MB VRAM)
                </div>
              ))}
            </div>
          )}
        </div>

        {/* 2. 双引擎一键切换 */}
        <div className="space-y-2">
          <div className="text-xs font-medium text-slate-400">推理引擎切换</div>
          <div className="grid grid-cols-2 gap-2">
            <button
              onClick={() => setEngine("local")}
              className={`rounded-xl py-2.5 text-xs font-medium border transition cursor-pointer ${
                engine === "local"
                  ? "border-emerald-500 bg-emerald-500/20 text-emerald-300"
                  : "border-slate-700 bg-slate-900 text-slate-400 hover:bg-slate-800"
              }`}
            >
              🖥️ 本地离线
            </button>
            <button
              onClick={() => setEngine("cloud")}
              className={`rounded-xl py-2.5 text-xs font-medium border transition cursor-pointer ${
                engine === "cloud"
                  ? "border-sky-500 bg-sky-500/20 text-sky-300"
                  : "border-slate-700 bg-slate-900 text-slate-400 hover:bg-slate-800"
              }`}
            >
              ☁️ 云端 DeepSeek
            </button>
          </div>

          {engine === "local" && (
            <select
              value={selectedModel}
              onChange={(e) => setSelectedModel(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-200 focus:border-emerald-500 focus:outline-none"
            >
              {(status.local_models.length > 0 ? status.local_models : ["qwen2.5:7b"]).map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </select>
          )}
        </div>

        {/* 3. 纯离线 Agentic RAG 工具与知识库 */}
        <div className="flex-1 flex flex-col gap-2.5 border-t border-slate-800 pt-3">
          <label className="flex items-center justify-between text-xs cursor-pointer select-none">
            <div>
              <span className="font-medium text-slate-200">🤖 启用 AI Agent 工具</span>
              <p className="text-[10px] text-slate-500">时间 · AST精准计算 · 自主查知识库</p>
            </div>
            <input
              type="checkbox"
              checked={useAgent}
              onChange={(e) => setUseAgent(e.target.checked)}
              className="h-4 w-4 accent-sky-500 cursor-pointer"
            />
          </label>

          <label className="flex items-center justify-between text-xs cursor-pointer select-none">
            <span className="font-medium text-slate-300">🧠 启用离线语义 RAG</span>
            <input
              type="checkbox"
              checked={useRag}
              onChange={(e) => setUseRag(e.target.checked)}
              className="h-4 w-4 accent-emerald-500 cursor-pointer"
            />
          </label>

          <label className="cursor-pointer rounded-xl border border-dashed border-sky-500/50 bg-sky-500/10 p-3 text-center hover:bg-sky-500/20 transition">
            <div className="text-xs font-medium text-sky-300">+ 上传 PDF / TXT / MD 隐私文档</div>
            <input type="file" accept=".pdf,.txt,.md" onChange={handleUpload} className="hidden" />
          </label>

          {uploadMsg && (
            <div className="rounded-lg bg-slate-800 px-3 py-2 text-xs text-slate-200">{uploadMsg}</div>
          )}

          <div className="flex-1 min-h-24 overflow-y-auto rounded-xl bg-slate-950/60 p-3 border border-slate-800">
            <div className="text-xs text-slate-400 mb-2">
              已向量化：<span className="text-emerald-400 font-semibold">{docsInfo.total_chunks}</span> 个语义片段
            </div>
            {docsInfo.files.length === 0 ? (
              <p className="text-xs text-slate-500">暂未导入私有文档</p>
            ) : (
              <ul className="space-y-1.5 text-xs text-slate-300">
                {docsInfo.files.map((fname) => (
                  <li key={fname} className="truncate rounded bg-slate-800/80 px-2 py-1">
                    📄 {fname}
                  </li>
                ))}
              </ul>
            )}
          </div>

          <button
            onClick={handleClearDocs}
            className="rounded-lg border border-slate-700 py-1.5 text-xs text-slate-400 hover:bg-slate-800 hover:text-slate-200 cursor-pointer"
          >
            清空向量知识库
          </button>
        </div>
      </aside>

      {/* 右侧主区域：流式对话 + 实时测速勋章 */}
      <main className="flex-1 flex flex-col">
        <header className="flex items-center justify-between border-b border-slate-800 px-6 py-4">
          <div className="flex items-center gap-2.5">
            <span
              className={`rounded-full px-3 py-1 text-xs font-medium ${
                engine === "local"
                  ? "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30"
                  : "bg-sky-500/15 text-sky-300 border border-sky-500/30"
              }`}
            >
              {engine === "local" ? `🟢 本地离线 · ${selectedModel}` : "🔵 云端 API · deepseek-chat"}
            </span>
            <span className="rounded-full bg-slate-800 px-2.5 py-1 text-[11px] text-slate-300">
              {useAgent ? "🤖 Agent：开" : "🤖 Agent：关"}
            </span>
            <span className="rounded-full bg-slate-800 px-2.5 py-1 text-[11px] text-slate-300">
              {useRag ? "🧠 语义 RAG：开" : "💬 纯对话模式"}
            </span>
          </div>
          <button
            onClick={handleClearHistory}
            className="rounded-lg bg-rose-600/90 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-rose-500 cursor-pointer"
          >
            清空对话
          </button>
        </header>

        <div className="flex-1 overflow-y-auto p-6 space-y-5">
          {messages.length === 0 && (
            <div className="text-center text-sm text-slate-500 mt-24 space-y-2">
              <div className="text-2xl">⚡</div>
              <div>左侧一键切换【本地 RTX GPU】与【云端 DeepSeek】，实时对比吐字速度！</div>
              <div className="text-xs text-slate-600">也可以上传 PDF/TXT 文档，体验 100% 离线语义向量问答</div>
            </div>
          )}

          {messages.map((msg, idx) => (
            <div
              key={msg.id || idx}
              className={`flex flex-col ${msg.role === "user" ? "items-end" : "items-start"}`}
            >
              <div
                className={`max-w-2xl rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                  msg.role === "user"
                    ? "bg-blue-600 text-white rounded-br-sm whitespace-pre-wrap"
                    : "bg-slate-800/90 text-slate-100 rounded-bl-sm border border-slate-700/60 markdown-body"
                }`}
              >
                {/* === 🌟 v2.1 TODO 2（3 行！）：用户消息照旧显示原文，AI 消息交给 <ReactMarkdown> 渲染！ ===
                    提示：把下面一行替换成三元判断：
                      {msg.role === "user" ? (
                        msg.content
                      ) : (
                        <ReactMarkdown remarkPlugins={[remarkGfm]}>
                          {msg.content || (loading && idx === messages.length - 1 ? "思考中..." : "")}
                        </ReactMarkdown>
                      )}
                */}
                                {msg.role === "user" ? (
                  msg.content
                ) : (
                  <ReactMarkdown remarkPlugins={[remarkGfm]}>
                    {msg.content || (loading && idx === messages.length - 1 ? "思考中..." : "")}
                  </ReactMarkdown>
                )}
              </div>

              {/* 每条 AI 回复下方显示专属推理测速勋章！ */}
              {msg.role === "assistant" && msg.tokens_per_sec > 0 && (
                <div className="mt-1.5 flex items-center gap-2 text-[11px] text-slate-400 px-1">
                  <span className={msg.engine === "local" ? "text-emerald-400" : "text-sky-400"}>
                    {msg.engine === "local" ? "🖥️ 本地" : "☁️ 云端"} {msg.model}
                  </span>
                  <span>·</span>
                  <span>首字 {(msg.ttft_ms / 1000).toFixed(2)}s</span>
                  <span>·</span>
                  <span>总耗时 {(msg.elapsed_ms / 1000).toFixed(2)}s</span>
                  <span>·</span>
                  <span className="text-amber-300 font-medium">⚡ {msg.tokens_per_sec} tokens/s</span>
                </div>
              )}
            </div>
          ))}
          <div ref={bottomRef} />
        </div>

        {/* 底部输入框 */}
        <div className="border-t border-slate-800 p-4">
          <div className="mx-auto flex max-w-4xl gap-3">
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.nativeEvent.isComposing) handleSend();
              }}
              placeholder={
                engine === "local"
                  ? `向本地显卡 (${selectedModel}) 提问，断网也能畅聊...`
                  : "向云端 DeepSeek API 提问..."
              }
              className="flex-1 rounded-xl border border-slate-700 bg-slate-900 px-4 py-3 text-sm text-white placeholder-slate-500 focus:border-emerald-500 focus:outline-none"
            />
            <button
              onClick={handleSend}
              disabled={loading}
              className="rounded-xl bg-emerald-600 px-6 py-3 text-sm font-medium text-white hover:bg-emerald-500 disabled:opacity-50 cursor-pointer"
            >
              {loading ? "生成中..." : "发送"}
            </button>
          </div>
        </div>
      </main>
    </div>
  );
}
