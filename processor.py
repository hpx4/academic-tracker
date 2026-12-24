import os
from dotenv import load_dotenv
from openai import OpenAI
from db import get_conn

load_dotenv()

client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url="https://api.deepseek.com"
)

PROMPT = """You are an academic progress tracking assistant.
Summarize the following paper abstract into three parts:
1. Core result (one sentence)
2. Key data / method
3. Significance or limitation

Rules:
- If the abstract claims "first proof", "major breakthrough", or "significantly outperforms" but is an arXiv preprint, add a separate line at the end: ⚠️ Unverified: preprint claim, not yet peer-reviewed.
- If no such claim, do not add this label.
- Output in English. Bold key terms and numbers using **markdown**.

Abstract: {abstract}"""

def process(limit=5):
    conn = get_conn()
    rows = conn.execute(
        "SELECT id, abstract FROM papers WHERE signal_hit=1 AND ai_summary IS NULL LIMIT ?",
        (limit,)
    ).fetchall()
    if not rows:
        print("没有待加工的论文（当前没有命中 signal_hit 的未加工论文）")
        conn.close()
        return
    for pid, abstract in rows:
        print(f"正在加工 {pid} ...")
        resp = client.chat.completions.create(
            model="deepseek-chat",
            messages=[{"role": "user", "content": PROMPT.format(abstract=abstract)}],
        )
        summary = resp.choices[0].message.content
        conn.execute("UPDATE papers SET ai_summary=? WHERE id=?", (summary, pid))
        conn.commit()
        print(f"完成 {pid}")
    conn.close()

if __name__ == "__main__":
    process()