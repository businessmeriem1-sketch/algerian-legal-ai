#!/usr/bin/env python3
"""Build a versioned dense index for EXACTLY the chunk file in config.CHUNKS_PATH. Never overwrites."""
import json, sys, time, hashlib, os
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config
from retrieval.engine import index_text
def md5(p, _b=1 << 20):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for blk in iter(lambda: f.read(_b), b''): h.update(blk)
    return h.hexdigest()
def main():
    out = config.INDEX_DIR; out.mkdir(parents=True, exist_ok=True)
    if (out/'embeddings.npy').exists(): sys.exit(f'REFUSING to overwrite existing index in {out}')
    os.environ.setdefault('HF_HUB_OFFLINE', '0')   # allow the first model download
    import numpy as np, torch
    from sentence_transformers import SentenceTransformer
    torch.set_num_threads(max(1, (os.cpu_count() or 4) - 1))
    chunks = [json.loads(l) for l in open(config.CHUNKS_PATH, encoding='utf-8') if l.strip()]
    texts = [index_text(c) for c in chunks]
    device = 'cuda' if torch.cuda.is_available() else 'mps' if torch.backends.mps.is_available() else 'cpu'; print('device:', device, flush=True)
    model = SentenceTransformer(config.EMBED_MODEL, device=device); model.max_seq_length = config.EMBED_MAX_SEQ
    t0 = time.time(); order = sorted(range(len(texts)), key=lambda i: len(texts[i]))   # length-sorted batches = faster on CPU
    emb = np.zeros((len(texts), model.get_sentence_embedding_dimension()), dtype=np.float32)
    B = 32
    for s in range(0, len(order), B):
        idx = order[s:s + B]; emb[idx] = model.encode([texts[i] for i in idx], batch_size=B, normalize_embeddings=True, show_progress_bar=False)
        if (s // B) % 20 == 0: print(f'{s}/{len(order)} {time.time() - t0:.0f}s', flush=True)
    assert np.isfinite(emb).all() and emb.shape[0] == len(chunks)
    np.save(out/'embeddings.npy', emb)
    json.dump([c['chunk_id'] for c in chunks], open(out/'chunk_ids.json', 'w'))
    json.dump({'index_version': 'retrieval_v2', 'model': config.EMBED_MODEL, 'max_seq_length': config.EMBED_MAX_SEQ, 'dim': int(emb.shape[1]), 'dtype': 'float32',
               'normalized': True, 'n_chunks': len(chunks), 'chunks_file': str(config.CHUNKS_PATH), 'chunks_md5': md5(config.CHUNKS_PATH),
               'chunk_ids_md5': hashlib.md5(json.dumps([c['chunk_id'] for c in chunks]).encode()).hexdigest(), 'seconds': round(time.time() - t0, 1),
               'built_at': time.strftime('%Y-%m-%d %H:%M:%S'), 'index_text': 'doc type + number + title[:200] + article label + chunk_text'},
              open(out/'index_manifest.json', 'w'), indent=1, ensure_ascii=False)
    print('DONE', emb.shape, f'{time.time() - t0:.0f}s')
if __name__ == '__main__': main()
