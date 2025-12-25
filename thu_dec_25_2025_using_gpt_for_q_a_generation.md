# Copilot Chat Conversation Export: Using GPT for Q&A generation

**User:** @frankxzx
**Thread URL:** https://github.com/copilot/c/eeadb1ac-da12-49aa-a999-2c4076a83997

## @frankxzx

要对 pdf 做预处理 喂给大模型，生成 Q&A 对，帮我设计一下方案

## Copilot

下面是一个实用的 PDF 预处理与 Q&A 对生成方案，按步骤拆解，并给出可落地的工具与参数建议。整体目标是：稳健提取文本、保持结构、做片段化并构建检索，然后用大模型生成高质量问答对。

## 1) 文本与结构抽取
- 优先使用保留版面/结构的解析器：`PyMuPDF` 或 `pdfplumber`。对扫描件需 OCR。
- OCR 场景：`tesseract`（开源，中文+英文训练集）或 `PaddleOCR`（中英混排更好），注意版面方向/旋转校正。
- 结构保留策略：
  - 页码、标题（基于字体大小/粗细）、段落、表格（`camelot`/`tabula`）。
  - 提取时生成统一 JSON：`{page, block_id, type: text/table/figure, bbox, text, font_size, bold, heading_level}`。

## 2) 清洗与规整
- 处理异常：
  - 连字/断行修复：正则合并行内换行；保留段落空行。
  - 页眉页脚去除：基于重复模式（首尾 2-3 行文本+位置）。
  - 表格：用 `camelot`/`tabula` 转 CSV/TSV，保留原页码和标题。
- 正文分块：
  - 规则切分：按标题层级、段落长度（例如 200-400 字/块）合并。
  - 表格/公式块单独存储，标注类型，供后续检索。
- 去重与噪声：移除空白页、目录页可选保留为结构提示；合并相邻同主题块。

## 3) 语义分块与向量化
- 分块原则：覆盖上下文、避免过长，中文 150-300 字/块；如需更长上下文，可滑窗 30%-50% 重叠。
- 嵌入模型（中文/中英混排）：
  - 开源：`m3e-base`、`text-embedding-3-large`（如可用）、`bge-m3`。
  - 维度与存储：用 Milvus / PgVector / Chroma，存 `chunk_id, text, page, heading, type, bbox, source_pdf, hash`。
- 向量索引：HNSW（m=32, ef_construction=200, ef_search=64-128），或 IVFPQ 大规模时。

## 4) 检索与重排
- 首段检索：向量召回 top-k（建议 k=8-12）。
- 交叉编码器重排：`bge-reranker-large` / `jina-reranker`，保留 3-5 条。
- 规则补充：同页或同标题的相邻块可扩展上下文。

## 5) Q&A 对生成流程
- 生成策略：
  1) 随机/分层抽样块（覆盖章节、表格、概念、数字描述）。
  2) Prompt 大模型生成问答，要求：
     - “仅基于提供的上下文回答；回答中标注来源页码/标题；若无依据则回答‘未在文档中找到’。”
     - 控制输出长度（问句 < 30 字，答句 < 120 字，可配置）。
     - 类型多样化：事实性、解释性、对比性、数值/表格引用、步骤/流程。
  3) 对表格块，要求回答引用表格数值并注明表格页码。
- 质量过滤：
  - 规则检查：是否引用了非上下文信息；是否包含“可能/猜测”等。
  - 语义相似度回查：问题与答案都与来源块做余弦相似度过滤（阈值如 0.3/0.4）。
  - 去重：问题文本 hash（MinHash/SimHash），避免近重复。
- 输出格式示例（JSONL）：
  ```json
  {"question":"……","answer":"……(来源：p12，章节：3.2)","source_page":12,"source_heading":"3.2 …","chunk_ids":["c123","c124"]}
  ```

## 6) 管道示例（Python 生态）
- 抽取/清洗：`PyMuPDF` + `pdfplumber`（文本与版面）; `camelot-py`（表格）; `PaddleOCR`（扫描件）。
- 分块与特征：自定义脚本，输出统一 JSON。
- 向量化：`sentence-transformers` + `faiss`/Milvus/pgvector。
- 重排：`FlagEmbedding/bge-reranker-large`。
- 生成：`OpenAI GPT-4o` 或 `qwen-turbo/claude` 等，带严格指令。
- 评测：抽样人工审阅 + 自动校验（上下文覆盖率/否定兜底）。

## 7) 数据安全与合规
- 敏感信息脱敏：正则/NER 过滤身份证、电话、邮箱；必要时对答案和块做掩码。
- 日志落盘：仅存处理元信息与 hash，不存原文；可配置本地离线全流程。

## 8) 参数推荐汇总
- 分块：200-300 字，重叠 30%-40%。
- 向量 top-k：8-12；重排保留 3-5。
- 生成问答批次：每批 5-20 个块；问题多样化模板 6-8 类。
- HNSW：m=32, ef_construction=200, ef_search=64-128。

## 9) 落地步骤（最小可用版）
1. 抽取：跑 `PyMuPDF`，落 JSON（含页码/标题/块类型）。
2. 清洗+分块：规则去页眉页脚，200-300 字分块，标注 page/heading。
3. 嵌入入库：`bge-m3` + Milvus/pgvector。
4. 生成 Q&A：按块抽样 + rerank + 大模型生成，输出 JSONL。
5. 质检：相似度过滤 + 手动抽检小样。
6. 部署：提供检索 API（/search）和 Q&A 生成任务 API（/generate_qa）。

如需具体代码模板（提取、分块、嵌入、生成 Prompt）、或选定某个模型/向量库的配置示例，请告诉我。

## @frankxzx

详细 解释 抽取：跑 PyMuPDF，落 JSON（含页码/标题/块类型）。
清洗+分块：规则去页眉页脚，200-300 字分块，标注 page/heading。
嵌入入库：bge-m3 + Milvus/pgvector。
生成 Q&A：按块抽样 + rerank + 大模型生成，输出 JSONL。
质检：相似度过滤 + 手动抽检小样。
部署：提供检索 API（/search）和 Q&A 生成任务 API（/generate_qa）。

## Copilot

下面按步骤详细展开实现要点、示例代码/伪代码、数据格式和接口设计，便于直接落地。

---

## 1) 抽取：PyMuPDF -> JSON（含页码/标题/块类型）
目标：保留页码、版面位置信息、标题层级、块类型（text/table/figure）。

要点：
- 用 `fitz`（PyMuPDF）读取页面，遍历 blocks 和 spans，记录 bbox、字体大小/粗细。
- 通过字体大小/粗细/是否全大写等启发式推断 heading_level。
- 表格单独处理：可先用 PyMuPDF 抽文本块，再用 `camelot`/`tabula` 提取结构化表格，整合到 JSON。

示例代码框架（文本抽取）：
```python
import fitz, json, statistics

def detect_heading_level(span, size_thresholds=(14, 12)):
    size = span['size']
    if size >= size_thresholds[0]: return 1
    if size >= size_thresholds[1]: return 2
    return 0

def extract_pdf(path):
    doc = fitz.open(path)
    blocks_out = []
    for page_id, page in enumerate(doc, start=1):
        blocks = page.get_text("dict")["blocks"]
        for bi, b in enumerate(blocks):
            if b["type"] != 0:  # 0 = text
                continue
            text = ""
            spans = []
            for line in b["lines"]:
                for span in line["spans"]:
                    spans.append(span)
                    text += span["text"]
                text += "\n"
            if not text.strip():
                continue
            # 用最大字体推断标题
            sizes = [s["size"] for s in spans if s.get("text", "").strip()]
            max_size = max(sizes) if sizes else 0
            heading_level = detect_heading_level({"size": max_size})
            blocks_out.append({
                "block_id": f"p{page_id}_b{bi}",
                "page": page_id,
                "type": "text",
                "bbox": b["bbox"],
                "text": text.strip(),
                "max_font_size": max_size,
                "heading_level": heading_level,
            })
    return blocks_out

if __name__ == "__main__":
    data = extract_pdf("input.pdf")
    with open("output.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
```

表格补充（示意）：
- 用 `camelot.read_pdf("input.pdf", pages="all")` 得到表格 DF，序列化为 TSV 并存 `type="table"`，含 `page`、`bbox`（可用 `table._bbox`）和 `title`（从临近 text block 取上方最近的 heading）。

输出 JSON 结构示例（一个块）：
```json
{
  "block_id": "p3_b5",
  "page": 3,
  "type": "text",
  "bbox": [50.2, 120.0, 540.8, 260.5],
  "text": "……段落内容……",
  "max_font_size": 13.5,
  "heading_level": 2
}
```

---

## 2) 清洗 + 分块
目标：去页眉页脚、修复断行、按长度分块，保留 page/heading。

规则与实现：
- 页眉页脚去除：统计每页首尾 2-3 行的重复文本，出现频次 > 50% 页数则剔除。
- 断行修复：将行内换行替换为空格；保留空行作为段落分隔。
  - 例：`text = re.sub(r'(?<!\n)\n(?!\n)', ' ', text)`
- 分块策略：
  - 以 heading 作为软边界；按 200-300 字（或 token 约 150-220）切块。
  - 若块 < 80 字且与前一块同页同 heading，可合并。
  - 表格块不切分，单独存。

分块伪代码：
```python
def split_into_chunks(blocks, target_len=250, overlap=0.35):
    chunks = []
    buf, buf_len = [], 0
    for b in blocks:
        if b["type"] == "table":
            if buf:
                chunks.append(pack(buf))
                buf, buf_len = [], 0
            chunks.append(pack([b], is_table=True))
            continue
        text = clean_text(b["text"])
        words = list(text)
        i = 0
        while i < len(words):
            if buf_len >= target_len:
                chunks.append(pack(buf))
                # 重叠
                overlap_n = int(target_len * overlap)
                buf = buf[-overlap_n:]
                buf_len = sum(len(x["text"]) for x in buf)
            take = min(target_len - buf_len, len(words) - i)
            segment = "".join(words[i:i+take])
            buf.append({**b, "text": segment})
            buf_len += len(segment)
            i += take
    if buf:
        chunks.append(pack(buf))
    return chunks
```

chunk 输出字段示例：
```json
{
  "chunk_id": "c_00123",
  "text": "……分块后的文本……",
  "page_start": 3,
  "page_end": 4,
  "heading": "2.1 模型介绍",
  "heading_level": 2,
  "type": "text",
  "source_blocks": ["p3_b5", "p4_b1"]
}
```

---

## 3) 嵌入入库：bge-m3 + Milvus/pgvector
流程：
1) 载入 `bge-m3`（支持多语）。
2) 对每个 chunk 生成 embedding。
3) 写入向量库，存 metadata：`chunk_id, page_start/end, heading, type, source_pdf, hash(text)`。

Milvus（pymilvus）示例：
```python
from pymilvus import connections, FieldSchema, CollectionSchema, DataType, Collection
from sentence_transformers import SentenceTransformer

embedder = SentenceTransformer("BAAI/bge-m3")
dim = embedder.get_sentence_embedding_dimension()

# 连接
connections.connect(host="localhost", port="19530")

# 定义表
fields = [
    FieldSchema(name="chunk_id", dtype=DataType.VARCHAR, is_primary=True, max_length=64),
    FieldSchema(name="page_start", dtype=DataType.INT64),
    FieldSchema(name="page_end", dtype=DataType.INT64),
    FieldSchema(name="heading", dtype=DataType.VARCHAR, max_length=256),
    FieldSchema(name="type", dtype=DataType.VARCHAR, max_length=16),
    FieldSchema(name="source_pdf", dtype=DataType.VARCHAR, max_length=256),
    FieldSchema(name="hash", dtype=DataType.VARCHAR, max_length=64),
    FieldSchema(name="embedding", dtype=DataType.FLOAT_VECTOR, dim=dim),
]
schema = CollectionSchema(fields, description="pdf chunks")
col = Collection("pdf_chunks", schema=schema)
# 建索引 HNSW
col.create_index("embedding", {"index_type": "HNSW", "metric_type": "COSINE",
                               "params": {"M": 32, "efConstruction": 200}})
col.load()

# 插入
def upsert_chunks(chunks, source_pdf):
    texts = [c["text"] for c in chunks]
    embs = embedder.encode(texts, batch_size=32, normalize_embeddings=True)
    data = [
        [c["chunk_id"] for c in chunks],
        [c["page_start"] for c in chunks],
        [c["page_end"] for c in chunks],
        [c.get("heading","") for c in chunks],
        [c.get("type","text") for c in chunks],
        [source_pdf]*len(chunks),
        [hash_text(c["text"]) for c in chunks],
        embs.tolist(),
    ]
    col.upsert(data)
```

pgvector 方案类似：`embedding` 存为 `vector(dim)`，检索用 `cosine_distance`.

---

## 4) 生成 Q&A：按块抽样 + rerank + 大模型生成
流程：
1) 抽样：可按章节分层抽样，或根据 top-k 检索结果生成问答；也可全量覆盖每个 chunk 生成 1-2 个问答。
2) 召回：用嵌入检索 top-k（8-12）+ rerank。
   - rerank 模型：`bge-reranker-large`，输入格式 `[query, passage]`。
3) Prompt 生成：要求只基于提供上下文，标注来源页码/标题，未命中则回答“未在文档中找到”。

Rerank 伪代码：
```python
from FlagEmbedding import FlagReranker
reranker = FlagReranker("BAAI/bge-reranker-large", use_fp16=True)

def rerank(query, passages, topn=5):
    pairs = [[query, p["text"]] for p in passages]
    scores = reranker.compute_score(pairs, normalize=True)
    ranked = sorted(zip(passages, scores), key=lambda x: x[1], reverse=True)
    return [r[0] for r in ranked[:topn]]
```

生成 Prompt 模板（示例）：
```
你是一个基于文档的助手。仅依据提供的上下文回答。
要求：
- 问题用中文，答案简洁（<120字）。
- 答案必须注明来源页码和小节标题；若无法回答，输出“未在文档中找到”。
- 不要编造上下文外的信息。
<上下文>
{{ctx}}
</上下文>
请给出1-3个多样化问题及答案对（事实性、解释性、数值/表格引用等）。
输出 JSON 数组，字段：question, answer, source_page, source_heading, chunk_ids。
```

输出 JSONL 示例：
```json
{"question":"模型训练数据来源是什么？","answer":"文档指出训练数据来自公开数据集A和内部语料B。(来源：p5，章节：2.1 数据)","source_page":5,"source_heading":"2.1 数据","chunk_ids":["c_0012","c_0013"]}
```

---

## 5) 质检：相似度过滤 + 手动抽检
- 规则校验：
  - 答案是否含“未在文档中找到”兜底；若未引用来源信息则丢弃。
  - 问题/答案与上下文的余弦相似度阈值（如 0.35）；过低丢弃。
  - 去重：对问题文本做 SimHash/MinHash，相似度高的只保留一个。
- 语义回查：
  - 将生成的 Q 与来源 chunk 再做一次检索，确保 top1/ top3 命中原 chunk；未命中则标记低质量。
- 人工抽检：
  - 抽样 2-5% 逐条对照原文。
  - 记录错误类型（幻觉/页码错误/表格误读）以调整 prompt 和阈值。

---

## 6) 部署 API 设计
提供两个接口：`/search`（检索）和 `/generate_qa`（生成问答）。

### /search
- Request:
```json
{
  "query": "模型训练数据来源",
  "top_k": 8
}
```
- Flow：嵌入检索 top_k -> rerank 取 3-5。
- Response:
```json
{
  "query": "...",
  "results": [
    {
      "chunk_id": "c_0012",
      "score": 0.82,
      "text": "……",
      "page_start": 5,
      "page_end": 5,
      "heading": "2.1 数据",
      "source_pdf": "docA.pdf"
    }
  ]
}
```

### /generate_qa
- Request:
```json
{
  "source_pdf": "docA.pdf",
  "sampling": {"per_heading": 2, "max_total": 200},
  "top_k": 10,
  "rerank_topn": 5,
  "model": "gpt-4o"
}
```
- Flow：按抽样策略取 chunk -> 生成 -> 质检 -> 返回/落盘 JSONL。
- Response:
```json
{
  "count": 180,
  "file": "s3://.../qa_docA.jsonl"
}
```

---

## 7) 参数与默认值建议
- 分块：200-300 字，重叠 30%-40%；过短块合并。
- 检索：embedding top-k=10；rerank 取 3-5。
- 索引：HNSW M=32, efConstruction=200, efSearch=64-128。
- 质检阈值：问/答 对 chunk 余弦相似度 ≥ 0.35；SimHash 相似度 < 0.85 视为不重复。
- 表格：表格块不切分，回答需注明表格页码。

---

## 8) 最小可用流水线（可先跑通）
1. PyMuPDF 抽取 text blocks -> JSON；Camelot 抽表格 -> JSON；合并。
2. 清洗（去页眉页脚/断行）+ 200-300 字分块，标注 page/heading。
3. 嵌入：bge-m3；入 Milvus/pgvector，建 HNSW。
4. 召回+rerank -> 调大模型生成 Q&A（带来源要求）。
5. 质检：相似度+去重，抽样人工校验。
6. 提供 `/search` 和 `/generate_qa` API。

如需：更具体的代码（页眉页脚去除、分块实现、Milvus/pgvector DDL、生成端到端脚本），或要换成本地大模型/私有部署，请告知。

## @frankxzx

写入向量库 是必须的吗？如果没有 infra 怎么办， bge-m3 是什么，需要新的 infra 吗我们用的 AzureOpenAI

## Copilot

不是“必须”，但强烈建议有向量检索。你可以按资源情况分三档：

### 0. 零额外基础设施
- 小规模（几百～几千块）：直接在内存用 FAISS/Annoy/HNSWlib 维护本地索引，或简单余弦暴力检索。
  - 流程：分块 -> 调 Azure OpenAI 的 embedding（如 `text-embedding-3-large`）-> 存本地文件（JSON + .npy）-> 用 FAISS/HNSWlib 做 top‑k 搜索。
  - 无需服务端：可以在批处理脚本里完成生成 Q&A。

### 1. 轻量可持久化
- 用 SQLite + 嵌入文件，检索时加载到 FAISS/HNSWlib；或用 Chroma/Weaviate-embedded（本地模式）。
- 优点：不需要独立 DB/向量库服务，单机即可；数据量到几十万块仍可用（取决于内存）。

### 2. 云/服务化（推荐）
- 已有 Azure 体系，可直接用：
  - Azure OpenAI Embeddings（如 `text-embedding-3-large`）+ Azure Cognitive Search（ACS）向量索引。
  - 不想建 ACS，也可用 Azure 上的 PostgreSQL + pgvector（需要建表和索引）。
- 好处：支持多租户、ACL、横向扩展；有现成 API。

---

#### bge-m3 是什么？
- 开源中文/多语通用嵌入模型（BAAI/bge-m3），维度 ~1024，多语召回好，需本地/自托管推理（需要 GPU/CPU）。
- 如果你已经在用 Azure OpenAI，并希望少改动 infra，直接用 Azure OpenAI 的 embedding 接口即可，无需引入 bge-m3。
- 只在你想节省调用费用或需完全离线时，才考虑自托管 bge-m3。

---

### 如果没有向量库（或不想新开服务）怎么办？
- 用 Azure OpenAI embedding + 本地 FAISS 文件：
  1) 生成分块（200-300 字）。
  2) 批量调用 Azure OpenAI embedding -> 得到向量矩阵。
  3) 用 FAISS `IndexHNSWFlat`/`IndexFlatIP` 构建索引，落盘（`.index` 文件）。
  4) 检索时加载 index，top‑k 召回后做 rerank -> 生成答案。
- 这样不需要常驻服务，只是多了一个本地索引文件，适合定期批处理/离线 Q&A 生成。

---

### Azure OpenAI 方案速配
- 嵌入：`text-embedding-3-large`（或 `-small` 成本低一点）。
- 向量索引选项：
  - Azure Cognitive Search：直接支持向量字段 + 过滤，可做在线检索 API。
  - 本地 FAISS：离线批处理/轻量服务。
  - Azure Database for PostgreSQL + pgvector：需要建表与索引，但不复杂。
- 生成：用你的 Azure OpenAI gpt-4o/gpt-4o-mini；保持“必须引用上下文，未命中则回答未找到”的指令。

---

### 什么时候可以不建向量库？
- 仅做一次性 Q&A 生成：可以分块后依次送入大模型，让模型“自问自答”基于单块/小批上下文，无检索，但质量和覆盖度较差。
- 文档极小（几十页内）：简单余弦暴力搜索即可，不必建索引。
- 但若要“问答检索”或“高覆盖高精度 Q&A 批量生成”，向量检索+（可选）重排是质量与效率的关键。

---

如果想要 Azure OpenAI + 本地 FAISS 的最小可用示例（含分块、调用 embedding、建/查索引）或 Azure Cognitive Search 的 schema 示例，告诉我，我给你具体代码模板。

## @frankxzx

现在的方案是 分块 之后 直接 给 gpt 分析，返回 QA data 存在 传统数据库，可行吗？

## Copilot

可行，但请注意质量和覆盖风险。建议加几项防护，尽量在“无检索”前提下保证可信度。

### 方案可行性
- 流程：分块 → 针对单块/小批上下文送入 GPT 生成问答 → 存传统数据库（如 Postgres/MySQL）。
- 适用：文档规模较小、离线批处理、不提供在线检索。
- 风险：问答只基于当前块/小批上下文，覆盖度依赖抽样；跨段信息、表格/图引用容易遗漏；幻觉风险上升。

### 降低风险的要点
1) 严格上下文约束  
   - Prompt 要求“仅基于提供的上下文回答；无法回答则输出‘未在文档中找到’；必须标注页码/标题/块ID”。
   - 每次只给有限块（如 1~3 块，200~500 字上下文），避免模型自行脑补。

2) 多样化抽样与覆盖  
   - 按章节/heading 分层抽样，每个章节至少 N 个块生成问答，避免只覆盖前几页。  
   - 表格块单独生成问答（要求引用表格数据并标页码）。

3) 质量过滤（即使无向量库也能做）  
   - 用 Azure OpenAI Embedding 计算问/答与源块的余弦相似度（小规模可暴力计算，无需索引），低于阈值（如 0.3~0.35）丢弃。  
   - 问题去重：SimHash/MinHash 对问题文本去近重复。  
   - 规则校验：答案必须含页码/标题/块ID；含“未找到”则标兜底或丢弃；禁止出现显著猜测词。

4) 表结构示例（传统数据库）
- `qa_pairs`：`id`, `question`, `answer`, `source_page`, `source_heading`, `chunk_ids`, `source_pdf`, `created_at`
- 可加 `question_vec`, `answer_vec`（embedding 向量或 base64/JSON 存），便于后续粗检或扩展检索。

5) 生成 Prompt 示例（中文）
```
你是基于文档的助手。仅依据提供的上下文回答。
要求：
- 给出 1-3 个多样化问答（事实/解释/数值或表格引用）。
- 无依据则回答“未在文档中找到”。
- 答案需注明来源页码和标题，标注 chunk_ids。
- 回答简洁（<120字）。
<上下文>
{{ctx}}
</上下文>
输出 JSON 数组，字段：question, answer, source_page, source_heading, chunk_ids。
```

6) 流程小结（无检索版）
- 分块：200-300 字，30-40% 重叠；表格块独立。
- 生成：按章节抽样，分批送 GPT。
- 过滤：余弦相似度回查（暴力即可），去重，规则校验。
- 入库：写入 `qa_pairs`，可选存 embedding 以备后用。

### 何时需要引入检索
- 当文档规模大、希望“覆盖全面/可在线问答”或要跨块/跨页整合信息时，引入嵌入+检索（ACS/pgvector/FAISS）效果会显著更好；否则模型在小上下文内容易遗漏或编造关联信息。

如果你需要：1) Azure OpenAI embedding 暴力余弦校验的代码片段，或 2) 生成批处理脚本示例（分块→调用 GPT→过滤→写 DB），告诉我，我给你具体代码模板。

## @frankxzx

好

## Copilot

收到！你是希望我直接给出以下哪类示例代码？

1) Azure OpenAI embedding + 暴力余弦相似度回查（Python）。  
2) 批处理脚本示例：分块 → 调 GPT 生成 Q&A → 过滤 → 写入数据库（PostgreSQL/MySQL）  
3) 两者都要。

告诉我你想要的选项及使用的数据库类型（Postgres/MySQL/SQLite），我直接给出可运行的模板。

## @frankxzx

3， Postgres

## Copilot

下面给出可直接落地的示例（Python），包含：

- 分块（简化版，假设已有提取后的 block 列表）。
- 调 Azure OpenAI Embedding 进行相似度校验（暴力余弦）。
- 调 Azure OpenAI GPT 生成 Q&A。
- 过滤（相似度阈值、去重）。
- 写入 PostgreSQL。

请根据你的环境填充 Azure 相关参数。

---

### 0. 环境依赖
```bash
pip install openai psycopg2-binary numpy tiktoken
```

---

### 1. 配置占位
```python
# config.py
AZURE_OPENAI_ENDPOINT = "https://<your-endpoint>.openai.azure.com"
AZURE_OPENAI_API_KEY = "<your-key>"
AZURE_EMBED_DEPLOYMENT = "text-embedding-3-large"
AZURE_CHAT_DEPLOYMENT = "gpt-4o"
PG_DSN = "postgresql://user:password@host:5432/dbname"
```

---

### 2. PostgreSQL 表结构
```sql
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

-- 可选：存 embedding 便于后续检索/质检
CREATE TABLE IF NOT EXISTS qa_embeddings (
  qa_id INT REFERENCES qa_pairs(id) ON DELETE CASCADE,
  question_vec VECTOR(3072), -- text-embedding-3-large 维度
  answer_vec   VECTOR(3072)
);
-- 安装 pgvector 扩展（一次性）：
-- CREATE EXTENSION IF NOT EXISTS vector;
```

---

### 3. 分块示例（简化）
假设已有提取后的 blocks：`[{"text": "...", "page": 3, "heading": "2.1", "block_id": "p3_b5"}]`
```python
# chunking.py
import re
from typing import List, Dict

def clean_text(t: str):
    # 行内换行 -> 空格，保留段落空行
    t = re.sub(r'(?<!\n)\n(?!\n)', ' ', t)
    return t.strip()

def chunk_blocks(blocks: List[Dict], target_len=250, overlap=0.35):
    chunks, buf, buf_len = [], [], 0
    cid = 0
    for b in blocks:
        text = clean_text(b["text"])
        words = list(text)
        i = 0
        while i < len(words):
            if buf_len >= target_len:
                chunks.append(pack(buf, cid)); cid += 1
                # overlap
                overlap_n = int(target_len * overlap)
                buf = buf[-overlap_n:]
                buf_len = sum(len(x["text"]) for x in buf)
            take = min(target_len - buf_len, len(words) - i)
            seg = "".join(words[i:i+take])
            buf.append({**b, "text": seg})
            buf_len += len(seg)
            i += take
    if buf:
        chunks.append(pack(buf, cid))
    return chunks

def pack(buf, cid):
    pages = [x["page"] for x in buf]
    return {
        "chunk_id": f"c_{cid:05d}",
        "text": "\n".join(x["text"] for x in buf),
        "page_start": min(pages),
        "page_end": max(pages),
        "heading": buf[0].get("heading", ""),
        "heading_level": buf[0].get("heading_level", 0),
        "source_blocks": [x["block_id"] for x in buf],
    }
```

---

### 4. Azure OpenAI 客户端封装
```python
# aoai_client.py
import openai
from config import AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_API_KEY, AZURE_EMBED_DEPLOYMENT, AZURE_CHAT_DEPLOYMENT

client = openai.AzureOpenAI(
    api_key=AZURE_OPENAI_API_KEY,
    api_version="2024-10-21",
    azure_endpoint=AZURE_OPENAI_ENDPOINT,
)

def embed_texts(texts):
    resp = client.embeddings.create(
        model=AZURE_EMBED_DEPLOYMENT,
        input=texts
    )
    return [d.embedding for d in resp.data]

def chat_generate(messages, temperature=0.3):
    return client.chat.completions.create(
        model=AZURE_CHAT_DEPLOYMENT,
        messages=messages,
        temperature=temperature,
    )
```

---

### 5. 余弦相似度（暴力，无需索引）
```python
# similarity.py
import numpy as np

def cosine(a, b):
    a = np.array(a); b = np.array(b)
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-8))

def pairwise_sim(vec, vecs):
    return [cosine(vec, v) for v in vecs]
```

---

### 6. 生成 Q&A（按 chunk 批处理）
- 每批给少量 chunk（例：1-3 个），限制上下文大小。
- 指令要求标注来源页码/标题/chunk_id，未命中则“未在文档中找到”。
```python
# generate_qa.py
import json
from aoai_client import chat_generate

PROMPT_TMPL = """你是基于文档的助手。仅依据提供的上下文回答。
要求：
- 给出1-3个多样化问答（事实/解释/数值或表格引用）。
- 无依据则回答“未在文档中找到”。
- 答案需注明来源页码和标题，标注 chunk_ids。
- 回答简洁（<120字）。
<上下文>
{ctx}
</上下文>
输出 JSON 数组，字段：question, answer, source_page, source_heading, chunk_ids。
"""

def build_context(chunks):
    parts = []
    for c in chunks:
        parts.append(f"[chunk_id={c['chunk_id']}, page={c['page_start']}, heading={c.get('heading','')}] {c['text']}")
    return "\n---\n".join(parts)

def generate_for_batch(chunks):
    ctx = build_context(chunks)
    messages = [
        {"role": "system", "content": "你是一个严谨的文档问答助手，只能使用提供的上下文。"},
        {"role": "user", "content": PROMPT_TMPL.format(ctx=ctx)}
    ]
    resp = chat_generate(messages)
    content = resp.choices[0].message.content
    try:
        data = json.loads(content)
        if isinstance(data, dict):  # 有时模型返回对象
            data = [data]
        return data
    except Exception:
        return []
```

---

### 7. 过滤（相似度回查 + 去重）
- 用嵌入做问/答与来源 chunk 的余弦，阈值如 0.32~0.35。
- 去重：用简单 hash 或字符串相似度（可加 SimHash）。
```python
# filter_qa.py
import hashlib
from aoai_client import embed_texts
from similarity import cosine

def text_hash(t): return hashlib.sha1(t.encode("utf-8")).hexdigest()

def filter_qa(pairs, chunk_map, sim_threshold=0.33):
    kept = []
    seen = set()
    for qa in pairs:
        qh = text_hash(qa["question"])
        if qh in seen:
            continue
        # 取第一个 chunk 做回查（可扩展为 max over all chunk_ids）
        cids = qa.get("chunk_ids") or []
        if not cids: 
            continue
        cid = cids[0]
        chunk = chunk_map.get(cid)
        if not chunk:
            continue
        vecs = embed_texts([qa["question"], qa["answer"], chunk["text"]])
        qv, av, cv = vecs
        if cosine(qv, cv) < sim_threshold and cosine(av, cv) < sim_threshold:
            continue
        kept.append(qa)
        seen.add(qh)
    return kept
```

---

### 8. 写入 PostgreSQL
```python
# db.py
import psycopg2
from config import PG_DSN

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
```

---

### 9. 主流程示例
假设已有 blocks（提取+清洗后的），按章节/顺序批处理，每批 1~3 个 chunk。
```python
# main.py
from chunking import chunk_blocks
from generate_qa import generate_for_batch
from filter_qa import filter_qa
from db import insert_qa_pairs

def run(blocks, source_pdf):
    chunks = chunk_blocks(blocks, target_len=250, overlap=0.35)
    chunk_map = {c["chunk_id"]: c for c in chunks}
    batch_size = 2
    all_kept = []
    for i in range(0, len(chunks), batch_size):
        batch = chunks[i:i+batch_size]
        raw = generate_for_batch(batch)
        kept = filter_qa(raw, chunk_map, sim_threshold=0.33)
        all_kept.extend(kept)
    if all_kept:
        insert_qa_pairs(all_kept, source_pdf)
    print(f"done, kept={len(all_kept)}")

if __name__ == "__main__":
    # 这里用假数据替代真实提取的 blocks
    sample_blocks = [
        {"text":"这是文档的第一段……", "page":1, "heading":"1 简介", "block_id":"p1_b1", "heading_level":1},
        {"text":"这是文档的第二段……", "page":1, "heading":"1 简介", "block_id":"p1_b2", "heading_level":1},
    ]
    run(sample_blocks, source_pdf="docA.pdf")
```

---

### 10. 关键可调参数
- 分块：`target_len=200~300`，`overlap=0.3~0.4`。
- 生成：批大小 1~3 块，`temperature=0.3`。
- 过滤：相似度阈值 `sim_threshold≈0.33`，可视验证后调整。
- 去重：`text_hash` 足够简单，需求高可换 SimHash。

---

### 11. 常见问题/提示
- 如果模型返回的 JSON 不规范，可在解析失败时追加二次提示或用正则截取 JSON。
- 相似度回查用暴力方式，对几千条以内足够；量大时再考虑向量索引。
- 表格块：可以标记 `type="table"`，上下文中提醒模型引用表格数据并注明页码。

需要进一步的：1) 页眉页脚去除/表格抽取样例，或 2) 更严格的 JSON 解析与重试逻辑，请再告诉我。

## @frankxzx

好生成可用代码

## Copilot

下面给出可直接运行的代码文件（Python 3.9+）。请先在 `config.py` 填入你的 Azure OpenAI 与 Postgres 配置。依赖：`pip install openai psycopg2-binary numpy tiktoken`。

```python name=config.py
# 填写你的配置
AZURE_OPENAI_ENDPOINT = "https://<your-endpoint>.openai.azure.com"
AZURE_OPENAI_API_KEY = "<your-key>"
AZURE_EMBED_DEPLOYMENT = "text-embedding-3-large"  # 你的 embedding 部署名
AZURE_CHAT_DEPLOYMENT = "gpt-4o"                   # 你的 chat 部署名

# Postgres 连接串
PG_DSN = "postgresql://user:password@host:5432/dbname"

# 维度：如 text-embedding-3-large 为 3072
EMBED_DIM = 3072
```

```python name=aoai_client.py
import openai
from config import (
    AZURE_OPENAI_ENDPOINT,
    AZURE_OPENAI_API_KEY,
    AZURE_EMBED_DEPLOYMENT,
    AZURE_CHAT_DEPLOYMENT,
)

client = openai.AzureOpenAI(
    api_key=AZURE_OPENAI_API_KEY,
    api_version="2024-10-21",
    azure_endpoint=AZURE_OPENAI_ENDPOINT,
)

def embed_texts(texts):
    resp = client.embeddings.create(
        model=AZURE_EMBED_DEPLOYMENT,
        input=texts
    )
    # resp.data 按输入顺序返回
    return [d.embedding for d in resp.data]

def chat_generate(messages, temperature=0.3):
    return client.chat.completions.create(
        model=AZURE_CHAT_DEPLOYMENT,
        messages=messages,
        temperature=temperature,
    )
```

```python name=chunking.py
import re
from typing import List, Dict

def clean_text(t: str):
    # 行内换行 -> 空格；保留空行
    t = re.sub(r'(?<!\n)\n(?!\n)', ' ', t)
    return t.strip()

def pack(buf, cid):
    pages = [x["page"] for x in buf]
    return {
        "chunk_id": f"c_{cid:05d}",
        "text": "\n".join(x["text"] for x in buf),
        "page_start": min(pages),
        "page_end": max(pages),
        "heading": buf[0].get("heading", ""),
        "heading_level": buf[0].get("heading_level", 0),
        "source_blocks": [x["block_id"] for x in buf],
    }

def chunk_blocks(blocks: List[Dict], target_len=250, overlap=0.35):
    """
    blocks: [{"text","page","heading","block_id","heading_level"}]
    target_len: 目标字数
    overlap: 重叠比例
    """
    chunks, buf, buf_len = [], [], 0
    cid = 0
    for b in blocks:
        text = clean_text(b["text"])
        words = list(text)
        i = 0
        while i < len(words):
            if buf_len >= target_len:
                chunks.append(pack(buf, cid)); cid += 1
                overlap_n = int(target_len * overlap)
                buf = buf[-overlap_n:]
                buf_len = sum(len(x["text"]) for x in buf)
            take = min(target_len - buf_len, len(words) - i)
            seg = "".join(words[i:i+take])
            buf.append({**b, "text": seg})
            buf_len += len(seg)
            i += take
    if buf:
        chunks.append(pack(buf, cid))
    return chunks
```

```python name=similarity.py
import numpy as np

def cosine(a, b):
    a = np.array(a); b = np.array(b)
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-8))
```

```python name=filter_qa.py
import hashlib
from aoai_client import embed_texts
from similarity import cosine

def text_hash(t): 
    return hashlib.sha1(t.encode("utf-8")).hexdigest()

def filter_qa(pairs, chunk_map, sim_threshold=0.33):
    """
    pairs: [{"question","answer","source_page","source_heading","chunk_ids"}]
    chunk_map: {chunk_id: chunk_dict}
    """
    kept, seen = [], set()
    for qa in pairs:
        qh = text_hash(qa.get("question",""))
        if qh in seen:
            continue
        cids = qa.get("chunk_ids") or []
        if not cids:
            continue
        cid = cids[0]
        chunk = chunk_map.get(cid)
        if not chunk:
            continue
        try:
            vecs = embed_texts([qa["question"], qa["answer"], chunk["text"]])
            qv, av, cv = vecs
        except Exception:
            continue
        if cosine(qv, cv) < sim_threshold and cosine(av, cv) < sim_threshold:
            continue
        kept.append(qa)
        seen.add(qh)
    return kept
```

```python name=generate_qa.py
import json
from aoai_client import chat_generate

PROMPT_TMPL = """你是基于文档的助手。仅依据提供的上下文回答。
要求：
- 给出1-3个多样化问答（事实/解释/数值或表格引用）。
- 无依据则回答“未在文档中找到”。
- 答案需注明来源页码和标题，标注 chunk_ids。
- 回答简洁（<120字）。
<上下文>
{ctx}
</上下文>
输出 JSON 数组，字段：question, answer, source_page, source_heading, chunk_ids。
"""

def build_context(chunks):
    parts = []
    for c in chunks:
        parts.append(f"[chunk_id={c['chunk_id']}, page={c['page_start']}, heading={c.get('heading','')}] {c['text']}")
    return "\n---\n".join(parts)

def generate_for_batch(chunks):
    ctx = build_context(chunks)
    messages = [
        {"role": "system", "content": "你是一个严谨的文档问答助手，只能使用提供的上下文。"},
        {"role": "user", "content": PROMPT_TMPL.format(ctx=ctx)}
    ]
    resp = chat_generate(messages)
    content = resp.choices[0].message.content
    try:
        data = json.loads(content)
        if isinstance(data, dict):
            data = [data]
        return data
    except Exception:
        return []
```

```python name=db.py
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
```

```python name=main.py
from chunking import chunk_blocks
from generate_qa import generate_for_batch
from filter_qa import filter_qa
from db import insert_qa_pairs, init_tables

def run(blocks, source_pdf):
    # 分块
    chunks = chunk_blocks(blocks, target_len=250, overlap=0.35)
    chunk_map = {c["chunk_id"]: c for c in chunks}

    batch_size = 2
    all_kept = []
    for i in range(0, len(chunks), batch_size):
        batch = chunks[i:i+batch_size]
        raw = generate_for_batch(batch)
        kept = filter_qa(raw, chunk_map, sim_threshold=0.33)
        all_kept.extend(kept)

    if all_kept:
        insert_qa_pairs(all_kept, source_pdf)
    print(f"done, kept={len(all_kept)}")

if __name__ == "__main__":
    init_tables()
    # 示例 blocks（请替换为真实提取+清洗后的 block 列表）
    sample_blocks = [
        {"text":"这是文档的第一段……", "page":1, "heading":"1 简介", "block_id":"p1_b1", "heading_level":1},
        {"text":"这是文档的第二段……", "page":1, "heading":"1 简介", "block_id":"p1_b2", "heading_level":1},
    ]
    run(sample_blocks, source_pdf="docA.pdf")
```

---

### 使用步骤
1) 填好 `config.py`。  
2) 安装依赖：`pip install openai psycopg2-binary numpy tiktoken`。  
3) 运行 `python main.py`（示例数据），替换 `sample_blocks` 为你真实的抽取+清洗结果。  
4) 结果写入 `qa_pairs` 表。  

如需：页眉页脚去除、表格抽取整合，或更严格的 JSON 解析重试逻辑，请告诉我。

## @frankxzx

将上面代码 在 github 上 生成 开源 repo，

## Copilot

我无法直接在 GitHub 上为你创建仓库，但可以提供完整的开源仓库结构和内容，你只需在本地创建文件后推送到你的 GitHub 仓库即可。下面是建议的目录、文件内容，以及推送步骤。

## 目录结构
```
pdf-qa-pipeline/
├─ README.md
├─ requirements.txt
├─ config.py
├─ aoai_client.py
├─ chunking.py
├─ similarity.py
├─ filter_qa.py
├─ generate_qa.py
├─ db.py
├─ main.py
└─ sql/
   └─ init.sql
```

## 文件内容

````markdown name=README.md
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
````

```text name=requirements.txt
openai
psycopg2-binary
numpy
tiktoken
```

```python name=config.py
# 填写你的配置
AZURE_OPENAI_ENDPOINT = "https://<your-endpoint>.openai.azure.com"
AZURE_OPENAI_API_KEY = "<your-key>"
AZURE_EMBED_DEPLOYMENT = "text-embedding-3-large"  # 你的 embedding 部署名
AZURE_CHAT_DEPLOYMENT = "gpt-4o"                   # 你的 chat 部署名

# Postgres 连接串
PG_DSN = "postgresql://user:password@host:5432/dbname"

# 维度：如 text-embedding-3-large 为 3072
EMBED_DIM = 3072
```

```python name=aoai_client.py
import openai
from config import (
    AZURE_OPENAI_ENDPOINT,
    AZURE_OPENAI_API_KEY,
    AZURE_EMBED_DEPLOYMENT,
    AZURE_CHAT_DEPLOYMENT,
)

client = openai.AzureOpenAI(
    api_key=AZURE_OPENAI_API_KEY,
    api_version="2024-10-21",
    azure_endpoint=AZURE_OPENAI_ENDPOINT,
)

def embed_texts(texts):
    resp = client.embeddings.create(
        model=AZURE_EMBED_DEPLOYMENT,
        input=texts
    )
    return [d.embedding for d in resp.data]

def chat_generate(messages, temperature=0.3):
    return client.chat.completions.create(
        model=AZURE_CHAT_DEPLOYMENT,
        messages=messages,
        temperature=temperature,
    )
```

```python name=chunking.py
import re
from typing import List, Dict

def clean_text(t: str):
    # 行内换行 -> 空格；保留空行
    t = re.sub(r'(?<!\n)\n(?!\n)', ' ', t)
    return t.strip()

def pack(buf, cid):
    pages = [x["page"] for x in buf]
    return {
        "chunk_id": f"c_{cid:05d}",
        "text": "\n".join(x["text"] for x in buf),
        "page_start": min(pages),
        "page_end": max(pages),
        "heading": buf[0].get("heading", ""),
        "heading_level": buf[0].get("heading_level", 0),
        "source_blocks": [x["block_id"] for x in buf],
    }

def chunk_blocks(blocks: List[Dict], target_len=250, overlap=0.35):
    """
    blocks: [{"text","page","heading","block_id","heading_level"}]
    target_len: 目标字数
    overlap: 重叠比例
    """
    chunks, buf, buf_len = [], [], 0
    cid = 0
    for b in blocks:
        text = clean_text(b["text"])
        words = list(text)
        i = 0
        while i < len(words):
            if buf_len >= target_len:
                chunks.append(pack(buf, cid)); cid += 1
                overlap_n = int(target_len * overlap)
                buf = buf[-overlap_n:]
                buf_len = sum(len(x["text"]) for x in buf)
            take = min(target_len - buf_len, len(words) - i)
            seg = "".join(words[i:i+take])
            buf.append({**b, "text": seg})
            buf_len += len(seg)
            i += take
    if buf:
        chunks.append(pack(buf, cid))
    return chunks
```

```python name=similarity.py
import numpy as np

def cosine(a, b):
    a = np.array(a); b = np.array(b)
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-8))
```

```python name=filter_qa.py
import hashlib
from aoai_client import embed_texts
from similarity import cosine

def text_hash(t): 
    return hashlib.sha1(t.encode("utf-8")).hexdigest()

def filter_qa(pairs, chunk_map, sim_threshold=0.33):
    """
    pairs: [{"question","answer","source_page","source_heading","chunk_ids"}]
    chunk_map: {chunk_id: chunk_dict}
    """
    kept, seen = [], set()
    for qa in pairs:
        qh = text_hash(qa.get("question",""))
        if qh in seen:
            continue
        cids = qa.get("chunk_ids") or []
        if not cids:
            continue
        cid = cids[0]
        chunk = chunk_map.get(cid)
        if not chunk:
            continue
        try:
            vecs = embed_texts([qa["question"], qa["answer"], chunk["text"]])
            qv, av, cv = vecs
        except Exception:
            continue
        if cosine(qv, cv) < sim_threshold and cosine(av, cv) < sim_threshold:
            continue
        kept.append(qa)
        seen.add(qh)
    return kept
```

```python name=generate_qa.py
import json
from aoai_client import chat_generate

PROMPT_TMPL = """你是基于文档的助手。仅依据提供的上下文回答。
要求：
- 给出1-3个多样化问答（事实/解释/数值或表格引用）。
- 无依据则回答“未在文档中找到”。
- 答案需注明来源页码和标题，标注 chunk_ids。
- 回答简洁（<120字）。
<上下文>
{ctx}
</上下文>
输出 JSON 数组，字段：question, answer, source_page, source_heading, chunk_ids。
"""

def build_context(chunks):
    parts = []
    for c in chunks:
        parts.append(f"[chunk_id={c['chunk_id']}, page={c['page_start']}, heading={c.get('heading','')}] {c['text']}")
    return "\n---\n".join(parts)

def generate_for_batch(chunks):
    ctx = build_context(chunks)
    messages = [
        {"role": "system", "content": "你是一个严谨的文档问答助手，只能使用提供的上下文。"},
        {"role": "user", "content": PROMPT_TMPL.format(ctx=ctx)}
    ]
    resp = chat_generate(messages)
    content = resp.choices[0].message.content
    try:
        data = json.loads(content)
        if isinstance(data, dict):
            data = [data]
        return data
    except Exception:
        return []
```

```python name=db.py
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
```

```python name=main.py
from chunking import chunk_blocks
from generate_qa import generate_for_batch
from filter_qa import filter_qa
from db import insert_qa_pairs, init_tables

def run(blocks, source_pdf):
    chunks = chunk_blocks(blocks, target_len=250, overlap=0.35)
    chunk_map = {c["chunk_id"]: c for c in chunks}

    batch_size = 2
    all_kept = []
    for i in range(0, len(chunks), batch_size):
        batch = chunks[i:i+batch_size]
        raw = generate_for_batch(batch)
        kept = filter_qa(raw, chunk_map, sim_threshold=0.33)
        all_kept.extend(kept)

    if all_kept:
        insert_qa_pairs(all_kept, source_pdf)
    print(f"done, kept={len(all_kept)}")

if __name__ == "__main__":
    init_tables()
    # 示例 blocks（请替换为真实抽取+清洗后的 block 列表）
    sample_blocks = [
        {"text":"这是文档的第一段……", "page":1, "heading":"1 简介", "block_id":"p1_b1", "heading_level":1},
        {"text":"这是文档的第二段……", "page":1, "heading":"1 简介", "block_id":"p1_b2", "heading_level":1},
    ]
    run(sample_blocks, source_pdf="docA.pdf")
```

```sql name=sql/init.sql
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
```

## 推送到 GitHub 的步骤
```bash
git init
git add .
git commit -m "init pdf qa pipeline"
git branch -M main
git remote add origin https://github.com/<your-username>/pdf-qa-pipeline.git
git push -u origin main
```

完成后即可开源。需要补充：页眉页脚去除、表格抽取整合，或更严格的 JSON 解析重试逻辑，再告诉我。
