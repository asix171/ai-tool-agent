import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from openai import OpenAI

try:
    from src.db_tools import query_db, get_major_subject_stats
except ImportError:
    from db_tools import query_db, get_major_subject_stats


client = OpenAI(
    api_key=os.getenv("DASHSCOPE_API_KEY", ""),
    base_url=os.getenv(
        "DASHSCOPE_BASE_URL",
        "https://maas.qianwenaiapi.com/compatible-mode/v1",
    ),
)

MODEL = os.getenv("QWEN_CHAT_MODEL", "qwen3.8-flash")
BASE_DIR = Path(__file__).resolve().parent.parent
LOG_PATH = BASE_DIR / "data" / "agent_logs.jsonl"

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "query_db",
            "description": "执行只读 SELECT 查询，查询 SQLite 学生成绩库。",
            "parameters": {
                "type": "object",
                "properties": {
                    "sql": {
                        "type": "string",
                        "description": (
                            "合法的 SQLite SELECT 查询语句。表结构："
                            "students(student_id INTEGER, name TEXT, major TEXT)；"
                            "scores(id INTEGER, student_id INTEGER, subject TEXT, score REAL)。"
                            "scores.student_id 关联 students.student_id。"
                            "只能查询，不能修改数据。"
                        ),
                    }
                },
                "required": ["sql"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_major_subject_stats",
            "description": "按专业和科目统计学生人数、平均分、最高分、最低分。",
            "parameters": {
                "type": "object",
                "properties": {
                    "major": {
                        "type": "string",
                        "description": "专业名称，例如 软件工程、计算机科学",
                    },
                    "subject": {
                        "type": "string",
                        "description": "科目名称，例如 Python、数据库",
                    },
                },
                "required": ["major", "subject"],
            },
        },
    },
]


def log_event(event: dict) -> None:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    event["timestamp"] = datetime.now().isoformat(timespec="seconds")
    with LOG_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")


def run_agent(question: str, max_turns: int = 3) -> str:
    if not os.getenv("DASHSCOPE_API_KEY"):
        return "错误：没有检测到 DASHSCOPE_API_KEY，请先设置环境变量。"

    start = time.time()
    tool_events = []

    messages = [
        {
            "role": "system",
            "content": (
                "你是学生成绩库查询助手。需要查数据时必须调用工具；"
                "不要编造数据，最终回答必须依据工具返回结果。"
                "如果是按专业和科目统计人数、平均分、最高分、最低分，"
                "优先调用 get_major_subject_stats；其他自由查询用 query_db。"
            ),
        },
        {"role": "user", "content": question},
    ]

    final_answer = ""

    for _ in range(max_turns):
        response = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
        )

        msg = response.choices[0].message
        assistant_msg = {"role": "assistant", "content": msg.content}
        if msg.tool_calls:
            assistant_msg["tool_calls"] = [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments,
                    },
                }
                for tc in msg.tool_calls
            ]
        messages.append(assistant_msg)

        if not msg.tool_calls:
            final_answer = msg.content or ""
            break

        for tc in msg.tool_calls:
            name = tc.function.name
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}

            print(f"[Agent] 模型选择工具: {name}")
            print(f"[Agent] 工具参数: {args}")

            if name == "query_db":
                result = query_db(args.get("sql", ""))
            elif name == "get_major_subject_stats":
                result = get_major_subject_stats(
                    args.get("major", ""),
                    args.get("subject", ""),
                )
            else:
                result = {"ok": False, "error": f"未知工具: {name}"}

            print(f"[Tool] 执行结果: {result}")

            tool_events.append(
                {
                    "tool_name": name,
                    "arguments": args,
                    "result_ok": result.get("ok", False),
                    "result": result,
                }
            )

            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps(result, ensure_ascii=False),
                }
            )
    else:
        final_answer = "错误：超过最大工具调用轮数，模型可能陷入循环。"

    elapsed_ms = int((time.time() - start) * 1000)

    log_event(
        {
            "question": question,
            "model": MODEL,
            "tool_events": tool_events,
            "final_answer": final_answer,
            "elapsed_ms": elapsed_ms,
        }
    )

    return final_answer


def main():
    if len(sys.argv) < 2:
        print('用法: python src\\agent.py "软件工程专业数据库的平均分、最高分和最低分是多少？"')
        return

    question = sys.argv[1]
    answer = run_agent(question)
    print("\n=== 最终回答 ===")
    print(answer)


if __name__ == "__main__":
    main()