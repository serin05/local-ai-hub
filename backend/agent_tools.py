# LocalAI-Hub v2.2（升级 2 · Agentic RAG）：把本地语义向量库 + 精准计算 + 时间查询全部变成 AI Agent 工具！
#
# 💡 什么是面试官最爱的「Agentic RAG」？
#   - 普通 RAG：不管用户说“你好”还是“现在几点”，都傻傻地去搜一遍向量库。
#   - Agentic RAG：我们把 3 个本地工具交给大模型（本地 RTX 5060 qwen2.5:7b 和云端 DeepSeek 都支持！），
#     由模型自己思考决定：
#       1) 闲聊 -> 不调用任何工具，直接回答！
#       2) 问时间/算账 -> 自主调用 get_current_time / calculate！
#       3) 问私有文档 -> 自主调用 search_knowledge_base，触发你 M3 写的 bge-m3 离线语义向量库！

import ast
from datetime import datetime
import operator

from vector_rag import search_semantic_top_k

WEEKDAYS = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]

# 安全 AST 数学运算白名单（绝不用危险的 eval()，写完后我给你精讲为什么！）
_SAFE_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def _eval_node(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _SAFE_OPS:
        return _SAFE_OPS[type(node.op)](_eval_node(node.left), _eval_node(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _SAFE_OPS:
        return _SAFE_OPS[type(node.op)](_eval_node(node.operand))
    raise ValueError("不支持的表达式")


# === 工具 1（已写好）：获取本机精确日期、星期和时间 ===
def get_current_time():
    now = datetime.now()
    return f"{now.strftime('%Y-%m-%d %H:%M:%S')}（{WEEKDAYS[now.weekday()]}）"


# === 工具 2（已写好）：安全精准数学计算器（防大模型心算出错，且免疫 eval 注入风险！）===
def safe_calculate(expression):
    try:
        tree = ast.parse(expression.strip(), mode="eval")
        val = _eval_node(tree.body)
        return str(round(val, 6) if isinstance(val, float) else val)
    except Exception:
        return f"无法计算表达式：{expression}"


# === 🌟 TODO 1（半脱拐，约 5 行！）：把你 M3 的语义向量库封装成 Agent 工具 ===
# 需求：
#   1) 调用 hits = search_semantic_top_k(query, top_k=3)
#   2) 如果 hits 为空（if not hits:），返回 "知识库中未找到与该问题直接相关的资料。"
#   3) 否则，把每条命中结果 h 整理成字符串：
#      f"[来源:{h['filename']} | 语义相似度:{h['score']}] {h['content']}"
#      用 "\n\n".join(...) 拼成一整段字符串并返回！（也可以用 for 循环建列表再 "\n\n".join(parts)！）
def search_knowledge_base(query):
    hits = search_semantic_top_k(query, top_k=3)
    if not hits:
        return "知识库中未找到与该问题直接相关的资料"
    else:
        parts = []
        for h in hits:
            parts.append(f"[来源:{h['filename']} | 语义相似度:{h['score']}] {h['content']}")
        return "\n\n".join(parts)



# === 给大模型看的工具说明书（OpenAI 标准 JSON Schema，本地 qwen2.5:7b 与云端 DeepSeek 通用！）===
AGENT_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_current_time",
            "description": "获取用户电脑当前的精确日期、星期几和时间。当用户问现在几点、今天几号或星期几时调用。",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calculate",
            "description": "精准计算数学四则运算或乘方表达式，例如 '(18.5 * 3) * 0.8' 或 '2 ** 10'。遇到具体数字计算时优先调用。",
            "parameters": {
                "type": "object",
                "properties": {
                    "expression": {
                        "type": "string",
                        "description": "纯数字和运算符组成的数学表达式，如 '(18.5 * 3) * 0.8'",
                    }
                },
                "required": ["expression"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_knowledge_base",
            "description": "检索用户上传到本机私有知识库（PDF/TXT/MD）中的文档片段。当用户询问个人资料、笔记、文档内容或特定规章时调用。",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "用于语义检索的简洁中文或英文查询词",
                    }
                },
                "required": ["query"],
            },
        },
    },
]


# === 🌟 TODO 2（半脱拐，约 8 行！）：Agent 工具总调度器 ===
# 需求：根据大模型传来的工具名 name 和参数字典 args，分发调用上面的 3 个本地工具并返回结果字符串：
#   - 如果 name == "get_current_time"：返回 get_current_time()
#   - 如果 name == "calculate"：返回 safe_calculate(args.get("expression", ""))
#   - 如果 name == "search_knowledge_base"：返回 search_knowledge_base(args.get("query", ""))
#   - 否则：返回 f"未知工具：{name}"
def execute_tool(name, args):
    if name == "get_current_time":
        return get_current_time()
    if name == "calculate":
        return safe_calculate(args.get("expression", ""))
    elif name == "search_knowledge_base":
        return search_knowledge_base(args.get("query", ""))
    else:
        return f"未知工具, {name}"



# === 写完 2 个 TODO 后，直接右键运行本文件自测 3 个工具！===
if __name__ == "__main__":
    print("测试 1（时间）：", execute_tool("get_current_time", {}))
    print("测试 2（算账）：", execute_tool("calculate", {"expression": "(18.5 * 3) * 0.8"}))
    print("测试 3（查库）：", execute_tool("search_knowledge_base", {"query": "断电处理"}))
    print("测试 4（未知）：", execute_tool("fly_to_moon", {}))
