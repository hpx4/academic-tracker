from db import get_conn

conn = get_conn()
conn.execute("INSERT OR REPLACE INTO unlock_codes (code, used) VALUES ('TEST-2026', 0)")
conn.execute("DELETE FROM user_state WHERE key='search_unlocked'")
conn.commit()
rows = conn.execute("SELECT * FROM unlock_codes").fetchall()
print("当前解锁码:", rows)
conn.close()