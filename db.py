import psycopg2
from config import PG_DSN

def init_tables():
    conn = psycopg2.connect(PG_DSN)
    cur = conn.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS qa_pairs (
      id SERIAL PRIMARY KEY,
      question TEXT NOT NULL,
      answer TEXT NOT NULL,
      source_page INT,
      source_heading TEXT,
      chunk_ids TEXT[] DEFAULT '{}',
      source_pdf TEXT,
      created_at TIMESTAMPTZ DEFAULT NOW()
    );
    """)
    conn.commit()
    cur.close()
    conn.close()

def insert_qa_pairs(pairs, source_pdf):
    conn = psycopg2.connect(PG_DSN)
    cur = conn.cursor()
    for qa in pairs:
        cur.execute(
            """
            INSERT INTO qa_pairs (question, answer, source_page, source_heading, chunk_ids, source_pdf)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                qa["question"],
                qa["answer"],
                qa.get("source_page"),
                qa.get("source_heading"),
                qa.get("chunk_ids", []),
                source_pdf,
            )
        )
    conn.commit()
    cur.close()
    conn.close()