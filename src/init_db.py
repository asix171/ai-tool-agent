import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "school.db"

def init_db():
    DB_PATH.parent.mkdir(exist_ok=True)

    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE students (
        student_id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        major TEXT NOT NULL
    )
    """)

    cur.execute("""
    CREATE TABLE scores (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER NOT NULL,
        subject TEXT NOT NULL,
        score REAL NOT NULL,
        FOREIGN KEY (student_id) REFERENCES students(student_id)
    )
    """)

    students = [
        (1, "张三", "软件工程"),
        (2, "李四", "计算机科学"),
        (3, "王五", "软件工程"),
    ]

    scores = [
        (1, "Python", 92),
        (1, "数据库", 85),
        (2, "Python", 78),
        (2, "数据库", 88),
        (3, "Python", 65),
        (3, "数据库", 72),
    ]

    cur.executemany("INSERT INTO students VALUES (?, ?, ?)", students)
    cur.executemany(
        "INSERT INTO scores (student_id, subject, score) VALUES (?, ?, ?)",
        scores,
    )

    conn.commit()
    conn.close()
    print(f"数据库初始化完成: {DB_PATH}")


if __name__ == "__main__":
    init_db()