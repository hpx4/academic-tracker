import time
import requests
import xml.etree.ElementTree as ET
from db import get_conn

ESEARCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
EFETCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"

SIGNAL_WORDS = [
    "first", "prove", "proof", "breakthrough", "significant",
    "outperform", "novel", "state-of-the-art", "record", "discover"
]

def esearch(retmax=50):
    params = {
        "db": "pubmed",
        "term": "cancer OR protein OR gene OR cell OR therapy",  # 用具体关键词
        "retmax": retmax,
        "retmode": "json",
        "sort": "pub_date",
        "reldate": 7,        # 最近 7 天
        "datetype": "edat",  # 按入库日期
    }
    r = requests.get(ESEARCH_URL, params=params, timeout=60)
    r.raise_for_status()
    return r.json().get("esearchresult", {}).get("idlist", [])

def efetch(pmids):
    if not pmids:
        return []
    params = {
        "db": "pubmed",
        "id": ",".join(pmids),
        "retmode": "xml",
    }
    r = requests.get(EFETCH_URL, params=params, timeout=120)
    r.raise_for_status()
    root = ET.fromstring(r.text)
    items = []
    for article in root.findall(".//PubmedArticle"):
        pmid = article.findtext(".//PMID", default="")
        title = "".join(article.find(".//ArticleTitle").itertext()) if article.find(".//ArticleTitle") is not None else ""
        abstract_parts = []
        for ab in article.findall(".//AbstractText"):
            abstract_parts.append("".join(ab.itertext()))
        abstract = " ".join(abstract_parts).strip()
        journal = article.findtext(".//Journal/Title", default="")
        pub_year = article.findtext(".//PubDate/Year", default="")
        pub_month = article.findtext(".//PubDate/Month", default="")
        published = f"{pub_year}-{pub_month}" if pub_year else ""
        authors = []
        for a in article.findall(".//Author"):
            last = a.findtext("LastName", default="")
            fore = a.findtext("ForeName", default="")
            if last:
                authors.append(f"{fore} {last}".strip())
        url = f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/" if pmid else ""
        items.append({
            "title": title,
            "abstract": abstract,
            "authors": ", ".join(authors),
            "published_date": published,
            "url": url,
            "journal": journal,
        })
    return items

def save(items):
    conn = get_conn()
    cur = conn.cursor()
    count = 0
    for it in items:
        low = it["abstract"].lower()
        signal = 1 if any(k in low for k in SIGNAL_WORDS) else 0
        cur.execute("""
            INSERT OR IGNORE INTO papers
            (title, abstract, authors, category, source, published_date, url, signal_hit)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            it["title"], it["abstract"], it["authors"],
            "biomed", "PubMed", it["published_date"], it["url"], signal
        ))
        if cur.rowcount:
            count += 1
    conn.commit()
    conn.close()
    return count

if __name__ == "__main__":
    print("fetching PubMed recent ...")
    pmids = esearch(retmax=50)
    print(f"found {len(pmids)} PMIDs")
    time.sleep(0.5)  # 无 key 限 3 次/秒，这里留足余量
    items = efetch(pmids)
    n = save(items)
    print(f"saved {n} new PubMed papers")