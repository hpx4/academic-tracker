import secrets
import string
from db import get_conn

ALPHABET = string.ascii_uppercase + string.digits  # 去掉容易混淆的也可以自己排除

def gen_code(length=16):
    return "".join(secrets.choice(ALPHABET) for _ in range(length))

def main(count=10):
    conn = get_conn()
    codes = []
    for _ in range(count):
        code = gen_code(16)
        conn.execute("INSERT OR IGNORE INTO unlock_codes (code, used) VALUES (?, 0)", (code,))
        codes.append(code)
    conn.commit()
    conn.close()
    print(f"生成 {count} 个解锁码：")
    for c in codes:
        print(c)

if __name__ == "__main__":
    main(20)