import time
import feedparser
import requests
from db import get_conn

ARXIV_API = "http://export.arxiv.org/api/query"
CATEGORIES = [
    "cs.AI", "cs.LG", "cs.CL", "cs.CV",
    "math", "physics", "q-bio", "stat.ML"
]

SIGNAL_WORDS = [
    "first", "prove", "proof", "breakthrough", "significant",
    "outperform", "novel", "state-of-the-art", "sota", "record",
    "discover", "demonstrate"
]

def fetch(cat, max_results=50):
    params = {
        "search_query": f"cat:{cat}",
        "sortBy": "submittedDate",
        "sortOrder": "descending",
        "max_results": max_results,
    }
    r = requests.get(ARXIV_API, params=params, timeout=60)
    r.raise_for_status()
    return feedparser.parse(r.text)

def save(feed, cat):
    conn = get_conn()
    cur = conn.cursor()
    count = 0
    for entry in feed.entries:
        url = entry.get("id", "")
        title = entry.get("title", "").replace("\n", " ").strip()
        abstract = entry.get("summary", "").replace("\n", " ").strip()
        authors = ", ".join(a.name for a in entry.get("authors", []))
        published = entry.get("published", "")[:10]
        low = abstract.lower()
        signal = 1 if any(k in low for k in SIGNAL_WORDS) else 0

        cur.execute("""
            INSERT OR IGNORE INTO papers
            (title, abstract, authors, category, source, published_date, url, signal_hit)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (title, abstract, authors, cat, "arXiv", published, url, signal))
        if cur.rowcount:
            count += 1

    conn.commit()
    conn.close()
    return count

if __name__ == "__main__":
    total = 0
    for cat in CATEGORIES:
        print(f"fetching {cat} ...")
        try:
            feed = fetch(cat)
            n = save(feed, cat)
            total += n
            print(f"  saved {n}")
        except Exception as e:
            print(f"  error: {e}")
        time.sleep(3)  # arXiv 要求请求间隔 >= 3 秒
    print("total new:", total)