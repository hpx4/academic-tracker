from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill
from db import get_conn

def export():
    conn = get_conn()
    used = conn.execute(
        "SELECT code, unlocked_at FROM unlock_codes WHERE used=1 ORDER BY unlocked_at DESC"
    ).fetchall()
    unused = conn.execute(
        "SELECT code FROM unlock_codes WHERE used=0 ORDER BY code"
    ).fetchall()
    conn.close()

    wb = Workbook()
    ws = wb.active
    ws.title = "Unlock Codes"

    # 标题样式
    bold = Font(bold=True, size=12)
    left_fill = PatternFill("solid", fgColor="FCE4D6")   # 浅橙
    right_fill = PatternFill("solid", fgColor="E2EFDA")   # 浅绿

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

    # 左栏：已使用
    for i, (code, unlocked_at) in enumerate(used, start=3):
        ws.cell(row=i, column=1, value=code)
        ws.cell(row=i, column=2, value=str(unlocked_at or ""))

    # 右栏：未使用
    for i, (code,) in enumerate(unused, start=3):
        ws.cell(row=i, column=3, value=code)

    # 列宽
    ws.column_dimensions["A"].width = 22
    ws.column_dimensions["B"].width = 24
    ws.column_dimensions["C"].width = 22

    out = "unlock_codes.xlsx"
    wb.save(out)
    print(f"已导出: {out}")
    print(f"已使用: {len(used)} 个 | 未使用: {len(unused)} 个")

if __name__ == "__main__":
    export()