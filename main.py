import os
import re
from dotenv import load_dotenv
from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from db import get_conn
from auto_codes import ensure_codes

load_dotenv()
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")

app = FastAPI()
templates = Jinja2Templates(directory="templates")

def format_content(text):
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text or "")

def query_papers(sql, params=()):
    conn = get_conn()
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    result = []
    for r in rows:
        result.append({
            "title": r[0],
            "content": format_content(r[1]),
            "source": r[2],
            "published_date": r[3],
        })
    return result

@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    papers = query_papers("""
        SELECT title, COALESCE(ai_summary, abstract), source, published_date
        FROM papers ORDER BY published_date DESC LIMIT 20
    """)
    return templates.TemplateResponse(request=request, name="index.html", context={"papers": papers})

@app.get("/random", response_class=HTMLResponse)
def random_push(request: Request):
    papers = query_papers("""
        SELECT title, COALESCE(ai_summary, abstract), source, published_date
        FROM papers WHERE ai_summary IS NOT NULL ORDER BY RANDOM() LIMIT 1
    """)
    return templates.TemplateResponse(request=request, name="index.html", context={"papers": papers})

@app.get("/mainstream", response_class=HTMLResponse)
def mainstream(request: Request):
    papers = query_papers("""
        SELECT title, COALESCE(ai_summary, abstract), source, published_date
        FROM papers ORDER BY published_date DESC LIMIT 20
    """)
    return templates.TemplateResponse(request=request, name="index.html", context={"papers": papers})

@app.get("/featured", response_class=HTMLResponse)
def featured(request: Request):
    papers = query_papers("""
        SELECT title, COALESCE(ai_summary, abstract), source, published_date
        FROM papers WHERE is_featured = 1 ORDER BY published_date DESC
    """)
    return templates.TemplateResponse(request=request, name="index.html", context={"papers": papers})

def is_unlocked(request: Request) -> bool:
    return request.cookies.get("search_unlocked") == "1"

@app.get("/search", response_class=HTMLResponse)
def search_page(request: Request, q: str = ""):
    unlocked = is_unlocked(request)
    papers = []
    if unlocked and q.strip():
        # 防止 FTS5 特殊字符导致语法错误，用双引号包成短语
        raw = q.strip().replace('"', "").replace("-", " ")
        match_q = f'"{raw}"'
        conn = get_conn()
        try:
            rows = conn.execute("""
                SELECT p.title, COALESCE(p.ai_summary, p.abstract), p.source, p.published_date
                FROM papers p
                JOIN papers_fts f ON p.id = f.rowid
                WHERE papers_fts MATCH ?
                ORDER BY rank LIMIT 50
            """, (match_q,)).fetchall()
        except Exception:
            # 短语没匹配到或语法异常时，退回按词拆分 OR 查询
            terms = [t for t in raw.split() if t]
            if terms:
                or_q = " OR ".join(f'"{t}"' for t in terms)
                rows = conn.execute("""
                    SELECT p.title, COALESCE(p.ai_summary, p.abstract), p.source, p.published_date
                    FROM papers p
                    JOIN papers_fts f ON p.id = f.rowid
                    WHERE papers_fts MATCH ?
                    ORDER BY rank LIMIT 50
                """, (or_q,)).fetchall()
            else:
                rows = []
        conn.close()
        for r in rows:
            papers.append({
                "title": r[0],
                "content": format_content(r[1]),
                "source": r[2],
                "published_date": r[3],
            })

    return templates.TemplateResponse(
        request=request, name="search.html",
        context={"papers": papers, "unlocked": unlocked, "q": q}
    )

@app.post("/unlock")
def unlock(request: Request, code: str = Form(...)):
    code = code.strip().upper()
    conn = get_conn()
    row = conn.execute("SELECT used FROM unlock_codes WHERE UPPER(code)=?", (code,)).fetchone()
    ok = False
    if row and row[0] == 0:
        conn.execute("UPDATE unlock_codes SET used=1, unlocked_at=CURRENT_TIMESTAMP WHERE UPPER(code)=?", (code,))
        conn.commit()
        ok = True
    conn.close()

    if ok:
        # 每次成功使用一个码后，自检余量并更新 Excel
        try:
            ensure_codes()
        except Exception as e:
            print("ensure_codes error:", e)

        resp = RedirectResponse(url="/search", status_code=303)
        resp.set_cookie("search_unlocked", "1", max_age=60 * 60 * 24 * 30, httponly=True)
        return resp
    else:
        resp = RedirectResponse(url="/search", status_code=303)
        resp.delete_cookie("search_unlocked")
        return resp
def is_admin(request: Request) -> bool:
    return request.cookies.get("admin_authed") == "1"

@app.get("/admin", response_class=HTMLResponse)
def admin_page(request: Request):
    if not is_admin(request):
        return templates.TemplateResponse(
            request=request, name="admin_login.html",
            context={"error": None}
        )
    conn = get_conn()
    rows = conn.execute("""
        SELECT id, title, source, published_date, is_featured
        FROM papers WHERE ai_summary IS NOT NULL
        ORDER BY published_date DESC LIMIT 50
    """).fetchall()
    conn.close()
    papers = [
        {"id": r[0], "title": r[1], "source": r[2], "published_date": r[3], "is_featured": r[4]}
        for r in rows
    ]
    return templates.TemplateResponse(
        request=request, name="admin.html",
        context={"papers": papers}
    )

@app.post("/admin/login")
def admin_login(request: Request, password: str = Form(...)):
    if ADMIN_PASSWORD and password == ADMIN_PASSWORD:
        resp = RedirectResponse(url="/admin", status_code=303)
        resp.set_cookie("admin_authed", "1", max_age=60 * 60 * 24 * 7, httponly=True)
        return resp
    return templates.TemplateResponse(
        request=request, name="admin_login.html",
        context={"error": "Invalid password"}
    )

@app.post("/admin/feature/{paper_id}")
def toggle_feature(request: Request, paper_id: int):
    if not is_admin(request):
        return RedirectResponse(url="/admin", status_code=303)
    conn = get_conn()
    row = conn.execute("SELECT is_featured FROM papers WHERE id=?", (paper_id,)).fetchone()
    if row is not None:
        new_val = 0 if row[0] == 1 else 1
        conn.execute("UPDATE papers SET is_featured=? WHERE id=?", (new_val, paper_id))
        conn.commit()
    conn.close()
    return RedirectResponse(url="/admin", status_code=303)