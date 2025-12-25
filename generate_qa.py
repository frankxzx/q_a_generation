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