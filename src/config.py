"""環境変数による設定管理."""

from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings


class Neo4jSettings(BaseSettings):
    """Neo4j 接続設定."""

    uri: str = Field(
        default="bolt://localhost:7687", alias="NEO4J_URI"
    )
    user: str = Field(
        default="neo4j", alias="NEO4J_USER"
    )
    password: str = Field(
        default="password", alias="NEO4J_PASSWORD"
    )

    model_config = {"env_prefix": "NEO4J_", "extra": "ignore"}


class LLMSettings(BaseSettings):
    """LLM 設定 (LMStudio, OpenRouter, OpenAI 等に対応)."""

    service: str = Field(
        default="lmstudio", alias="LLM_SERVICE"
    )
    api_base: str = Field(
        default="http://localhost:1234/v1", alias="LLM_API_BASE"
    )
    api_key: str = Field(
        default="", alias="LLM_API_KEY"
    )
    model: str = Field(
        default="local-model", alias="LLM_MODEL"
    )
    cache_size: int = Field(
        default=500, alias="LLM_CACHE_SIZE"
    )
    cache_ttl_seconds: int = Field(
        default=3600, alias="LLM_CACHE_TTL_SECONDS"
    )
    default_temperature: float = Field(
        default=0.7, alias="LLM_DEFAULT_TEMPERATURE"
    )
    default_max_tokens: int = Field(
        default=2048, alias="LLM_DEFAULT_MAX_TOKENS"
    )
    cypher_temperature: float = Field(
        default=0.3, alias="LLM_CYPHER_TEMPERATURE"
    )
    answer_temperature: float = Field(
        default=0.5, alias="LLM_ANSWER_TEMPERATURE"
    )
    answer_max_tokens: int = Field(
        default=512, alias="LLM_ANSWER_MAX_TOKENS"
    )
    adaptive_temperature: float = Field(
        default=0.5, alias="LLM_ADAPTIVE_TEMPERATURE"
    )
    adaptive_max_tokens: int = Field(
        default=1024, alias="LLM_ADAPTIVE_MAX_TOKENS"
    )

    model_config = {"env_prefix": "LLM_", "extra": "ignore"}


class EmbeddingSettings(BaseSettings):
    """Embedding モデル設定."""

    model_name: str = Field(
        default="cl-nagoya/ruri-v3-310m", alias="EMBEDDING_MODEL"
    )
    dimension: int = Field(
        default=768, alias="EMBEDDING_DIMENSION"
    )
    server_url: str = Field(
        default="http://127.0.0.1:8100", alias="EMBEDDING_SERVER_URL"
    )
    healthcheck_timeout_seconds: float = Field(
        default=1.0, alias="EMBEDDING_HEALTHCHECK_TIMEOUT_SECONDS"
    )
    invoke_timeout_seconds: float = Field(
        default=30.0, alias="EMBEDDING_INVOKE_TIMEOUT_SECONDS"
    )
    batch_invoke_timeout_seconds: float = Field(
        default=60.0, alias="EMBEDDING_BATCH_INVOKE_TIMEOUT_SECONDS"
    )
    cache_size: int = Field(
        default=1000, alias="EMBEDDING_CACHE_SIZE"
    )

    model_config = {"env_prefix": "EMBEDDING_", "extra": "ignore"}


class RetrieverSettings(BaseSettings):
    """Retriever の検索・キャッシュ設定."""

    query_cache_size: int = Field(
        default=200, alias="RETRIEVER_QUERY_CACHE_SIZE"
    )
    query_cache_ttl_seconds: int = Field(
        default=300, alias="RETRIEVER_QUERY_CACHE_TTL"
    )
    vector_top_k: int = Field(
        default=20,
        alias="RETRIEVER_VECTOR_TOP_K",
    )
    vector_similarity_threshold: float = Field(
        default=0.5, alias="RETRIEVER_VECTOR_SIMILARITY_THRESHOLD"
    )
    adaptive_vector_top_k: int = Field(
        default=5, alias="RETRIEVER_ADAPTIVE_VECTOR_TOP_K"
    )
    parallel_execution: bool = Field(
        default=True, alias="RETRIEVER_PARALLEL_EXECUTION",
        description="Enable parallel execution for context expansion"
    )
    max_workers: int = Field(
        default=5, alias="RETRIEVER_MAX_WORKERS",
        description="Maximum number of parallel workers for context expansion"
    )
    parallel_threshold: int = Field(
        default=1, alias="RETRIEVER_PARALLEL_THRESHOLD",
        description="Minimum object count to enable parallel execution"
    )

    model_config = {"env_prefix": "RETRIEVER_", "extra": "ignore"}


class UISettings(BaseSettings):
    """UI and input settings."""

    input_method: str = Field(
        default="auto", alias="UI_INPUT_METHOD"
    )
    enable_ime_support: bool = Field(
        default=True, alias="UI_ENABLE_IME_SUPPORT"
    )

    model_config = {"env_prefix": "UI_", "extra": "ignore"}


class Settings(BaseSettings):
    """アプリケーション設定."""

    neo4j: Neo4jSettings = Field(
        default_factory=Neo4jSettings
    )
    llm: LLMSettings = Field(
        default_factory=LLMSettings
    )
    embedding: EmbeddingSettings = Field(
        default_factory=EmbeddingSettings
    )
    retriever: RetrieverSettings = Field(
        default_factory=RetrieverSettings
    )
    ui: UISettings = Field(
        default_factory=UISettings
    )

    model_config = {"extra": "ignore"}


def load_dotenv_if_exists() -> None:
    """.env ファイルが存在すれば読み込む."""
    from dotenv import load_dotenv

    env_path = Path.cwd() / ".env"
    if env_path.exists():
        load_dotenv(env_path)


def get_settings() -> Settings:
    """アプリケーション設定を取得する. .env があれば先に読み込みます."""
    load_dotenv_if_exists()
    return Settings(
        neo4j=Neo4jSettings(),
        llm=LLMSettings(),
        embedding=EmbeddingSettings(),
        retriever=RetrieverSettings(),
        ui=UISettings(),
    )
