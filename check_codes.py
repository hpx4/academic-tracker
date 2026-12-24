from db import get_conn

conn = get_conn()
rows = conn.execute("SELECT * FROM unlock_codes").fetchall()
print("unlock_codes:", rows)
state = conn.execute("SELECT * FROM user_state").fetchall()
print("user_state:", state)
conn.close()