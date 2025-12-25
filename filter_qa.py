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