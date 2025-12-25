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