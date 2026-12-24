import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "data" / "papers.db"
DB_PATH.parent.mkdir(exist_ok=True)

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=FULL")
    return conn

def init_db():
    conn = get_conn()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS papers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        abstract TEXT,
        authors TEXT,
        category TEXT,
        source TEXT,
        published_date TEXT,
        url TEXT UNIQUE,
        ai_summary TEXT,
        signal_hit INTEGER DEFAULT 0,
        is_verified INTEGER DEFAULT 0,
        is_featured INTEGER DEFAULT 0
    );

    CREATE TABLE IF NOT EXISTS push_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        paper_id INTEGER,
        push_type TEXT,
        pushed_at TEXT DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS unlock_codes (
        code TEXT PRIMARY KEY,
        used INTEGER DEFAULT 0,
        unlocked_at TEXT
    );

    CREATE TABLE IF NOT EXISTS user_state (
        key TEXT PRIMARY KEY,
        value TEXT
    );

    CREATE VIRTUAL TABLE IF NOT EXISTS papers_fts USING fts5(
        title, abstract, ai_summary,
        content=papers, content_rowid=id
        tokenize='porter unicode61'
    );

    CREATE TRIGGER IF NOT EXISTS papers_ai AFTER INSERT ON papers BEGIN
      INSERT INTO papers_fts(rowid, title, abstract, ai_summary)
      VALUES (new.id, new.title, new.abstract, new.ai_summary);
    END;

    CREATE TRIGGER IF NOT EXISTS papers_ad AFTER DELETE ON papers BEGIN
      INSERT INTO papers_fts(papers_fts, rowid, title, abstract, ai_summary)
      VALUES('delete', old.id, old.title, old.abstract, old.ai_summary);
    END;

    CREATE TRIGGER IF NOT EXISTS papers_au AFTER UPDATE ON papers BEGIN
      INSERT INTO papers_fts(papers_fts, rowid, title, abstract, ai_summary)
      VALUES('delete', old.id, old.title, old.abstract, old.ai_summary);
      INSERT INTO papers_fts(rowid, title, abstract, ai_summary)
      VALUES (new.id, new.title, new.abstract, new.ai_summary);
    END;
    """)
    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()
    print("数据库已初始化:", DB_PATH)