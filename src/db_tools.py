import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "school.db"
MAX_ROWS = 20
FORBIDDEN_KEYWORDS = [
    "INSERT", "UPDATE", "DELETE", "DROP", "ALTER",
    "CREATE", "REPLACE", "PRAGMA", "ATTACH", "DETACH",
    "VACUUM", "TRUNCATE",
]


def _is_safe_select(sql: str) -> tuple[bool, str]:
    cleaned = sql.strip()
    if not cleaned:
        return False, "SQL 不能为空"

    upper = cleaned.upper()
    if not upper.startswith("SELECT") and not upper.startswith("WITH"):
        return False, "只允许 SELECT 查询"

    for kw in FORBIDDEN_KEYWORDS:
        if kw in upper:
            return False, f"禁止包含关键字: {kw}"

    return True, ""


def query_db(sql: str) -> dict:
    if not DB_PATH.exists():
        return {"ok": False, "error": "数据库不存在，请先运行 python src/init_db.py"}

    safe, reason = _is_safe_select(sql)
    if not safe:
        return {"ok": False, "error": reason}

    try:
        # 只读模式打开，从数据库层面阻止写操作
        conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute(sql)
        rows = cur.fetchmany(MAX_ROWS)
        result = [dict(row) for row in rows]
        return {"ok": True, "rows": result, "row_count": len(result)}
    except Exception as e:
        return {"ok": False, "error": str(e)}
    finally:
        try:
            conn.close()
        except Exception:
            pass


def get_major_subject_stats(major: str, subject: str) -> dict:
    if not DB_PATH.exists():
        return {"ok": False, "error": "数据库不存在，请先运行 python src/init_db.py"}

    sql = """
    SELECT
        COUNT(*) AS student_count,
        AVG(sc.score) AS avg_score,
        MAX(sc.score) AS max_score,
        MIN(sc.score) AS min_score
    FROM students s
    JOIN scores sc ON s.student_id = sc.student_id
    WHERE s.major = ? AND sc.subject = ?
    """

    conn = None
    try:
        conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute(sql, (major, subject))
        row = cur.fetchone()
        data = dict(row) if row else {}
        if data.get("student_count", 0) == 0:
            return {"ok": True, "data": data, "message": "没有匹配记录"}
        return {"ok": True, "data": data}
    except Exception as e:
        return {"ok": False, "error": str(e)}
    finally:
        if conn is not None:
            conn.close()