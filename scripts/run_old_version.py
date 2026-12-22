#!/usr/bin/env python3
"""Start the app on the OLD 50-PDF data, to compare with the new version."""
import os, subprocess, sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent
A = R/'artifacts_final'
env = {**os.environ, 'ALAI_CHUNKS': str(A/'chunking/legal_chunks_final_v1_50pdf_backup.jsonl'),
       'ALAI_DOCS': str(A/'cleaning/documents_v3_1_50pdf_backup.jsonl'), 'ALAI_INDEX': str(A/'embeddings/retrieval_v2_50pdf_backup')}
sys.exit(subprocess.call([sys.executable, '-m', 'streamlit', 'run', str(R/'app.py'), '--server.port', '8502'], env=env))
