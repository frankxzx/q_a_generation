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