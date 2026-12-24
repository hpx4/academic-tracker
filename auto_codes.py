import secrets
import string
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill
from db import get_conn

ALPHABET = string.ascii_uppercase + string.digits
THRESHOLD = 10   # 低于 10 个未使用就补充
BATCH_SIZE = 15  # 每次补 15 个

def gen_code(length=16):
    return "".join(secrets.choice(ALPHABET) for _ in range(length))

def ensure_codes():
    conn = get_conn()
    unused_count = conn.execute(
        "SELECT COUNT(*) FROM unlock_codes WHERE used=0"
    ).fetchone()[0]

    added = 0
    if unused_count < THRESHOLD:
        for _ in range(BATCH_SIZE):
            code = gen_code(16)
            conn.execute(
                "INSERT OR IGNORE INTO unlock_codes (code, used) VALUES (?, 0)",
                (code,),
            )
            added += 1
        conn.commit()
        print(f"未使用码剩余 {unused_count} 个，已自动补充 {added} 个（目标 +{BATCH_SIZE}）")
    else:
        print(f"未使用码剩余 {unused_count} 个，无需补充")

    # 每次检查后都同步更新 Excel
    export_excel(conn)
    conn.close()

def export_excel(conn):
    used = conn.execute(
        "SELECT code, unlocked_at FROM unlock_codes WHERE used=1 ORDER BY unlocked_at DESC"
    ).fetchall()
    unused = conn.execute(
        "SELECT code FROM unlock_codes WHERE used=0 ORDER BY code"
    ).fetchall()

    wb = Workbook()
    ws = wb.active
    ws.title = "Unlock Codes"

    bold = Font(bold=True, size=12)
    left_fill = PatternFill("solid", fgColor="FCE4D6")
    right_fill = PatternFill("solid", fgColor="E2EFDA")

    ws["A1"] = "Used Codes"
    ws["A1"].font = bold
    ws["A1"].fill = left_fill
    ws["A1"].alignment = Alignment(horizontal="center")

    ws["C1"] = "Unused Codes"
    ws["C1"].font = bold
    ws["C1"].fill = right_fill
    ws["C1"].alignment = Alignment(horizontal="center")

    ws["A2"] = "Code"
    ws["B2"] = "Unlocked At"
    ws["C2"] = "Code"
    for cell in ("A2", "B2", "C2"):
        ws[cell].font = Font(bold=True)

    for i, (code, unlocked_at) in enumerate(used, start=3):
        ws.cell(row=i, column=1, value=code)
        ws.cell(row=i, column=2, value=str(unlocked_at or ""))

    for i, (code,) in enumerate(unused, start=3):
        ws.cell(row=i, column=3, value=code)

    ws.column_dimensions["A"].width = 22
    ws.column_dimensions["B"].width = 24
    ws.column_dimensions["C"].width = 22

    wb.save("unlock_codes.xlsx")
    print(f"Excel 已更新：已使用 {len(used)} 个，未使用 {len(unused)} 个")

if __name__ == "__main__":
    ensure_codes()