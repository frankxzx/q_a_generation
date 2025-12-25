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