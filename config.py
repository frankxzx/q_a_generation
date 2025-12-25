# 填写你的配置
AZURE_OPENAI_ENDPOINT = "https://<your-endpoint>.openai.azure.com"
AZURE_OPENAI_API_KEY = "<your-key>"
AZURE_EMBED_DEPLOYMENT = "text-embedding-3-large"  # 你的 embedding 部署名
AZURE_CHAT_DEPLOYMENT = "gpt-4o"                   # 你的 chat 部署名

# Postgres 连接串
PG_DSN = "postgresql://user:password@host:5432/dbname"

# 维度：如 text-embedding-3-large 为 3072
EMBED_DIM = 3072