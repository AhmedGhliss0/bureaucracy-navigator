"""Settings from environment variables. The only place configuration is read."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

StoreKind = Literal["memory", "postgres"]
EmbedderKind = Literal["hash", "local", "cohere"]
RerankerKind = Literal["cosine", "overlap", "local", "cohere"]
LlmKind = Literal["fake", "mistral", "groq", "ollama"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="NAVIGATOR_", env_file=".env", extra="ignore")

    store: StoreKind = "memory"
    database_url: str = "postgresql://navigator:navigator@localhost:5440/navigator"
    embedder: EmbedderKind = "hash"
    reranker: RerankerKind = "cosine"
    llm_provider: LlmKind = "fake"
    embedding_dimension: int = 384  # for hash and cohere; local models probe their own
    local_embedding_model: str = "jinaai/jina-embeddings-v2-base-de"
    local_reranker_model: str = "BAAI/bge-reranker-v2-m3-int8"

    cohere_api_key: str = ""
    mistral_api_key: str = ""
    mistral_model: str = "mistral-small-latest"
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    ollama_model: str = "qwen2.5:7b"
    ollama_base_url: str = "http://localhost:11434"

    # Read off the evaluation sweep for the cosine reranker (ADR-0007, docs/experiments.md).
    refusal_threshold: float = Field(default=0.45, ge=0.0, le=1.0)
    final_sources: int = Field(default=5, ge=1, le=10)

    allowlist_path: Path = Path("sources/allowlist.yaml")
    rules_path: Path = Path("rules/checklist.yaml")
    snapshot_dir: Path = Path("data/snapshots")
    log_level: str = "INFO"
