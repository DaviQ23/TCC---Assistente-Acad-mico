"""Etapa online de instalação: baixa somente pesos públicos, sem documentos."""
import os
os.environ.pop("HF_HUB_OFFLINE",None)
os.environ.pop("TRANSFORMERS_OFFLINE",None)
os.environ["HF_HUB_DISABLE_TELEMETRY"]="1"
from sentence_transformers import SentenceTransformer
SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2",device="cpu")
print("Embedding armazenado no cache local. O sistema pode operar offline.")
