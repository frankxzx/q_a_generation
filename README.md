# PDF Q&A Pipeline (Azure OpenAI + Postgres)

一个最小可用的 PDF 分块 -> GPT 生成问答 -> 相似度过滤 -> 存入 Postgres 的离线流水线示例。无需向量库，使用 Azure OpenAI embedding 做暴力余弦校验。

## 功能
- 分块：固定长度 + 重叠，保留页码/标题信息
- 生成：Azure OpenAI GPT 按上下文生成 1-3 个问答
- 过滤：embedding 余弦相似度回查、去重
- 入库：PostgreSQL 表存储问答（可扩展存 embedding）

## 快速开始
1. 安装依赖：`pip install -r requirements.txt`
2. 填写 `config.py`（Azure OpenAI endpoint/key/部署名，Postgres DSN）
3. 初始化表：`psql < sql/init.sql` 或运行 `python main.py` 会自动建表
4. 替换 `main.py` 中的 `sample_blocks` 为你的抽取+清洗后的块列表
5. 运行：`python main.py`

## 数据输入格式
`blocks` 列表元素示例：
```json
{
  "text": "段落文本……",
  "page": 3,
  "heading": "2.1 模型介绍",
  "block_id": "p3_b5",
  "heading_level": 2
}
```

## 参数建议
- 分块：target_len=200~300，overlap=0.30~0.40
- 过滤相似度阈值：sim_threshold≈0.33
- 生成模型：`gpt-4o`（或你的 Azure 部署名）
- embedding 模型：`text-embedding-3-large`（或你的 Azure 部署名）

## 说明
- 本示例不依赖向量库，适合中小规模离线生成。如果规模增大，可引入 FAISS/pgvector/ACS。
- 表格抽取、页眉页脚去除、JSON 解析重试等可按需扩展。