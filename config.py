"""Central configuration. Every path/model name is overridable by an environment variable."""
import os
from pathlib import Path
ROOT = Path(os.environ.get('ALAI_ROOT', Path(__file__).resolve().parent))
CHUNKS_PATH = Path(os.environ.get('ALAI_CHUNKS', ROOT/'artifacts_final/chunking/legal_chunks_final_v1.jsonl'))
DOCS_PATH = Path(os.environ.get('ALAI_DOCS', ROOT/'artifacts_final/cleaning/documents_v3_1.jsonl'))
INDEX_DIR = Path(os.environ.get('ALAI_INDEX', ROOT/'artifacts_final/embeddings/retrieval_v2'))
MANIFEST_CSV = ROOT/'joradp_manifest.csv'
EMBED_MODEL = os.environ.get('ALAI_EMBED_MODEL', 'sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2')
EMBED_MAX_SEQ = int(os.environ.get('ALAI_EMBED_MAX_SEQ', '256'))
# Optional cross-encoder for ranked search (needs a GPU to be fast). Empty => disabled.
RERANKER = os.environ.get('ALAI_RERANKER', '')            # e.g. BAAI/bge-reranker-v2-m3
# 0.145 was fitted on 18 questions of the 50-PDF set; it is not calibrated on the full corpus.
RERANK_THRESHOLD = float(os.environ.get('ALAI_RERANK_THRESHOLD', '0.145'))
RRF_K = 60
CANDIDATES = 100                   # per retriever before fusion
# Generation (optional). No model is assumed to exist, and none is ever downloaded.
LLM_PROVIDER = os.environ.get('ALAI_LLM_PROVIDER', 'ollama')   # ollama | mock (tests)
OLLAMA_URL = os.environ.get('ALAI_OLLAMA_URL', 'http://localhost:11434')
LLM_MODEL = os.environ.get('ALAI_LLM_MODEL', '')      # empty => extractive evidence-only mode
LLM_TIMEOUT = int(os.environ.get('ALAI_LLM_TIMEOUT', '180'))
LLM_TEMPERATURE = float(os.environ.get('ALAI_LLM_TEMPERATURE', '0'))
LLM_NUM_CTX = int(os.environ.get('ALAI_LLM_NUM_CTX', '6144'))
LLM_MAX_TOKENS = int(os.environ.get('ALAI_LLM_MAX_TOKENS', '0'))           # 0 => model default
LLM_EVIDENCE_CHARS = int(os.environ.get('ALAI_LLM_EVIDENCE_CHARS', '1400'))  # per evidence block
LLM_MIN_SUPPORT = float(os.environ.get('ALAI_LLM_MIN_SUPPORT', '0.5'))     # share of a sentence's words found in evidence; not calibrated
EVAL_DIR = ROOT/'artifacts_final/evaluation'
