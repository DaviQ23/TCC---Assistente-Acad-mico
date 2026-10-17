import os
from pathlib import Path
from pydantic import BaseModel, Field, model_validator
ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("ACADEMIC_DATA_DIR", str(ROOT / "backend/data")))
DATA.mkdir(parents=True, exist_ok=True)
DOCUMENTS = DATA / "documents"
DOCUMENTS.mkdir(exist_ok=True)
OLLAMA_URL = "http://127.0.0.1:11434"
class Settings(BaseModel):
    model: str = Field(default="llama3.2:3b", min_length=1, max_length=150)
    embedding: str = "sentence-transformers/all-MiniLM-L6-v2"
    chunk_size: int = Field(default=350, ge=50, le=1500)
    overlap: int = Field(default=60, ge=0)
    top_k: int = Field(default=3, ge=1, le=20)
    temperature: float = Field(default=0.1, ge=0, le=2)
    max_tokens: int = Field(default=512, ge=32, le=4096)
    seed: int = Field(default=42, ge=0)
    num_ctx: int = Field(default=8192, ge=2048, le=16384)
    @model_validator(mode="after")
    def validate_values(self):
        if self.overlap >= self.chunk_size: raise ValueError("Overlap deve ser menor que chunk size")
        if self.embedding != "sentence-transformers/all-MiniLM-L6-v2":
            raise ValueError("Esta versão utiliza all-MiniLM-L6-v2")
        return self
