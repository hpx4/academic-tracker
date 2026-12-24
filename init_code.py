from db import get_conn

conn = get_conn()
conn.execute("INSERT INTO papers_fts(papers_fts) VALUES('rebuild')")
conn.commit()
conn.close()
print("FTS 索引已重建")