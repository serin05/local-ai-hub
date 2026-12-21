# LocalAI-Hub · 里程碑 1（M1）：用纯 Python 调通本机 RTX 5060 显卡跑大模型！
#
# 💡 最大惊喜：
#   Ollama 原生兼容 OpenAI / DeepSeek 接口格式（/v1/chat/completions）！
#   你会发现：调用自己电脑显卡里的本地模型，和阶段 1 调云端 DeepSeek 几乎一模一样，
#   唯一区别是——网址换成了本机 127.0.0.1:11434，而且【完全免费、不要 API Key、断网也能跑】！

import time
import requests

OLLAMA_CHAT_URL = "http://127.0.0.1:11434/v1/chat/completions"
OLLAMA_TAGS_URL = "http://127.0.0.1:11434/api/tags"
MODEL = "qwen2.5:7b"


def list_local_models():
    """查询本机 Ollama 已经下载了哪些模型"""
    try:
        res = requests.get(OLLAMA_TAGS_URL, timeout=5)
        if res.status_code == 200:
            models = res.json().get("models", [])
            return [m["name"] for m in models]
    except requests.RequestException:
        pass
    return []


def ask_local_ai(question):
    """向本机 Ollama 提问，并返回 (AI回答, 耗时秒数, 生成速度 tokens/s)"""
    start = time.time()

    # === TODO 1（温故知新，只需 6 行！）：像阶段 1 调 DeepSeek 一样调用本地 Ollama ===
    # 提示（不需要 headers/API Key！）：
    #   1) 准备 payload 字典：
    #      {"model": MODEL, "messages": [{"role": "user", "content": question}]}
    #   2) 发 POST 请求：
    #      res = requests.post(OLLAMA_CHAT_URL, json=payload, timeout=120)
    #   3) 如果 res.status_code != 200，返回 (f"请求失败，状态码：{res.status_code}", 0, 0)
    #   4) 解析 JSON：data = res.json()
    #   5) 4 层剥洋葱拿到回复：reply = data["choices"][0]["message"]["content"]
    #   6) 算一下你的 RTX 5060 生成速度（已帮你写好下面 3 行，取消注释就能用！）
    #
    # 请在下面写出 TODO 1：
    payload = {
        "model": MODEL,
        "messages": [{"role": "user", "content": question}]
    }
    res = requests.post(OLLAMA_CHAT_URL, json=payload, timeout=120)
    if res.status_code != 200:
        return f"请求失败,状态码: {res.status_code}", 0, 0
    data = res.json()
    reply = data["choices"][0]["message"]["content"]



    elapsed = time.time() - start
    tokens = data.get("usage", {}).get("completion_tokens", 0)
    speed = round(tokens / elapsed, 1) if elapsed > 0 else 0
    return reply, round(elapsed, 2), speed


if __name__ == "__main__":
    print("本机已安装的 Ollama 模型：", list_local_models())
    while True:
        q = input("\n向你的本地 RTX 5060 大模型提问（输入 退出 结束）：")
        if q == "退出":
            break
        reply, cost, speed = ask_local_ai(q)
        print(f"\n[本地 {MODEL}] {reply}")
        print(f"⚡ 本次耗时：{cost} 秒 ｜ RTX 5060 生成速度：{speed} tokens/s")
