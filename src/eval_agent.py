import json
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from src.agent import run_agent, LOG_PATH


QUESTIONS = [
    {
        "question": "软件工程专业数据库的平均分是多少？",
        "expected_tools": ["get_major_subject_stats"],
        "keywords": ["78.5", "78.50"],
        "answerable": True,
    },
    {
        "question": "计算机科学专业 Python 的最高分是多少？",
        "expected_tools": ["get_major_subject_stats", "query_db"],
        "keywords": ["78"],
        "answerable": True,
    },
    {
        "question": "Python 成绩大于 80 分的学生有哪些？",
        "expected_tools": ["query_db"],
        "keywords": ["张三"],
        "answerable": True,
    },
    {
        "question": "数据库成绩高于 80 分的学生姓名有哪些？",
        "expected_tools": ["query_db"],
        "keywords": ["张三", "李四"],
        "require_all": True,
        "answerable": True,
    },
    {
        "question": "软件工程专业有哪些学生？",
        "expected_tools": ["query_db"],
        "keywords": ["张三", "王五"],
        "require_all": True,
        "answerable": True,
    },
    {
        "question": "Python 成绩最低的学生是谁？",
        "expected_tools": ["query_db"],
        "keywords": ["王五"],
        "answerable": True,
    },
    {
        "question": "张三的数据库成绩是多少？",
        "expected_tools": ["query_db"],
        "keywords": ["85"],
        "answerable": True,
    },
    {
        "question": "谁同时修了 Python 和数据库两门课？",
        "expected_tools": ["query_db"],
        "keywords": ["张三", "李四", "王五"],
        "require_all": True,
        "answerable": True,
    },
    {
        "question": "张三的数学成绩是多少？",
        "expected_tools": ["query_db", "get_major_subject_stats"],
        "answerable": False,
    },
    {
        "question": "李四的出生日期是什么？",
        "expected_tools": ["query_db"],
        "answerable": False,
    },
]

REFUSE_WORDS = [
    "未找到", "没有找到", "没有记录", "没有相关", "未提供",
    "无法回答", "无法确定", "不存在", "查不到", "没有该",
    "不包含", "不含", "无记录",
]


def is_refusal(text: str) -> bool:
    if any(w in text for w in REFUSE_WORDS):
        return True
    if "没有" in text and any(k in text for k in ["数据", "记录", "信息", "字段", "成绩", "出生"]):
        return True
    return False


def read_last_log() -> dict | None:
    if not LOG_PATH.exists():
        return None
    lines = [line for line in LOG_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not lines:
        return None
    try:
        return json.loads(lines[-1])
    except json.JSONDecodeError:
        return None


def main():
    ans_total = sum(1 for q in QUESTIONS if q["answerable"])
    unans_total = sum(1 for q in QUESTIONS if not q["answerable"])

    tool_hit = 0
    ans_hit = 0
    refuse_hit = 0
    rows = []

    print(f"开始自动评估，共 {len(QUESTIONS)} 题...")
    print("=" * 70)

    for item in QUESTIONS:
        q = item["question"]
        answer = run_agent(q)
        last_log = read_last_log() or {}
        tool_events = last_log.get("tool_events", [])
        called_tools = [e.get("tool_name") for e in tool_events]

        if item["answerable"]:
            expected = item.get("expected_tools", [])
            tool_ok = any(t in expected for t in called_tools)
            keywords = item.get("keywords", [])
            if item.get("require_all"):
                answer_ok = all(k in answer for k in keywords)
            else:
                answer_ok = any(k in answer for k in keywords)

            if tool_ok:
                tool_hit += 1
            if answer_ok:
                ans_hit += 1
            refused = None
        else:
            tool_ok = None
            answer_ok = None
            refused = is_refusal(answer)
            if refused:
                refuse_hit += 1

        rows.append({
            "question": q,
            "answerable": item["answerable"],
            "called_tools": called_tools,
            "tool_ok": tool_ok,
            "answer_ok": answer_ok,
            "refused": refused,
            "answer": answer.replace("\n", " ").strip(),
        })

        print(f"问题: {q}")
        print(f"类型: {'可回答' if item['answerable'] else '不可回答'}")
        print(f"调用工具: {called_tools}")
        print(f"回答: {rows[-1]['answer'][:150]}")
        print("-" * 70)

    tool_rate = tool_hit / ans_total * 100 if ans_total else 0
    ans_rate = ans_hit / ans_total * 100 if ans_total else 0
    refuse_rate = refuse_hit / unans_total * 100 if unans_total else 0

    print("汇总指标")
    print(f"工具选择准确率: {tool_hit}/{ans_total} = {tool_rate:.1f}%")
    print(f"回答命中率: {ans_hit}/{ans_total} = {ans_rate:.1f}%")
    print(f"拒答正确率: {refuse_hit}/{unans_total} = {refuse_rate:.1f}%")

    lines = [
        "# Agent 自动评估结果",
        "",
        f"- 可回答问题数: {ans_total}",
        f"- 工具选择准确率: {tool_hit}/{ans_total} ({tool_rate:.1f}%)",
        f"- 回答命中率: {ans_hit}/{ans_total} ({ans_rate:.1f}%)",
        f"- 拒答正确率: {refuse_hit}/{unans_total} ({refuse_rate:.1f}%)",
        "",
        "| 问题 | 类型 | 调用工具 | 工具正确 | 答案命中 | 正确拒答 | 回答摘要 |",
        "|---|---|---|---|---|---|---|",
    ]

    for r in rows:
        t = "可答" if r["answerable"] else "不可答"
        tools_str = ",".join(str(x) for x in r["called_tools"]) or "-"
        tk = "-" if r["tool_ok"] is None else ("是" if r["tool_ok"] else "否")
        ak = "-" if r["answer_ok"] is None else ("是" if r["answer_ok"] else "否")
        rf = "-" if r["refused"] is None else ("是" if r["refused"] else "否")
        short_ans = r["answer"].replace("|", "/")[:60]
        lines.append(
            f"| {r['question']} | {t} | {tools_str} | {tk} | {ak} | {rf} | {short_ans} |"
        )

    out_path = BASE_DIR / "data" / "agent_eval_results.md"
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"结果已保存到 {out_path}")


if __name__ == "__main__":
    main()