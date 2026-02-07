"""Embedding モデル用 FastAPI サーバー.

ruri-v3-310m モデルを事前ロードし、HTTP API 経由で Embedding を提供します.
一度起動したら起動しっぱなしにすることで、CLI 実行のたびにモデルをロードする
時間を省けます.

Usage:
    # サーバー起動 (デフォルトポート 8100)
    uv run python -m src.embedding_server

    # カスタムポートで起動
    uv run python -m src.embedding_server --port 8100
"""

import argparse
import logging
import os
import sys
import time
from contextlib import asynccontextmanager
from typing import AsyncGenerator

# 重いライブラリのインポート前に警告を抑制
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
logging.getLogger("sentence_transformers").setLevel(logging.WARNING)
logging.getLogger("huggingface_hub").setLevel(logging.WARNING)

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import uvicorn

# グローバルモデルインスタンス
_model = None
MODEL_NAME = "cl-nagoya/ruri-v3-310m"
DIMENSION = 768


class EmbedRequest(BaseModel):
    """Embedding リクエストボディ."""

    text: str
    is_query: bool = False


class EmbedBatchRequest(BaseModel):
    """バッチ Embedding リクエストボディ."""

    texts: list[str]
    is_query: bool = False


class EmbedResponse(BaseModel):
    """Embedding レスポンスボディ."""

    embedding: list[float]
    dimension: int


class EmbedBatchResponse(BaseModel):
    """バッチ Embedding レスポンスボディ."""

    embeddings: list[list[float]]
    dimension: int
    count: int


class HealthResponse(BaseModel):
    """ヘルスチェックのレスポンスボディ."""

    status: str
    model: str
    dimension: int


def load_model():
    """Embedding モデルをロードする."""
    global _model
    if _model is None:
        print(f"Loading embedding model: {MODEL_NAME}...")
        start = time.time()

        # ロード中の stderr 警告を抑制
        import warnings
        from tqdm import tqdm

        original_tqdm = tqdm.__init__

        def silent_tqdm(self, *args, **kwargs):
            kwargs["disable"] = True
            original_tqdm(self, *args, **kwargs)

        original_stderr = sys.stderr

        class WarningFilter:
            def write(self, msg: str) -> int:
                if "unauthenticated" in msg.lower() or "hf_token" in msg.lower():
                    return 0
                return original_stderr.write(msg)

            def flush(self) -> None:
                original_stderr.flush()

        tqdm.__init__ = silent_tqdm
        sys.stderr = WarningFilter()  # type: ignore[assignment]

        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                from sentence_transformers import SentenceTransformer

                _model = SentenceTransformer(MODEL_NAME)
        finally:
            tqdm.__init__ = original_tqdm
            sys.stderr = original_stderr

        elapsed = time.time() - start
        print(f"Model loaded in {elapsed:.2f}s")

    return _model


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """起動時にモデルをロードする."""
    load_model()
    print(f"Embedding server ready on http://localhost:{app.state.port}")
    yield


app = FastAPI(
    title="Embedding Server",
    description="FastAPI server for ruri-v3-310m embeddings",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/health", response_model=HealthResponse)
async def health():
    """ヘルスチェックエンドポイント."""
    if _model is None:
        raise HTTPException(status_code=503, detail="Model not loaded")
    return HealthResponse(
        status="healthy",
        model=MODEL_NAME,
        dimension=DIMENSION,
    )


@app.post("/embed", response_model=EmbedResponse)
async def embed(request: EmbedRequest):
    """単一テキストの Embedding を生成する."""
    if _model is None:
        raise HTTPException(status_code=503, detail="Model not loaded")

    prefix = "クエリ: " if request.is_query else "文章: "
    embedding = _model.encode(
        f"{prefix}{request.text}",
        normalize_embeddings=True,
    )

    return EmbedResponse(
        embedding=embedding.tolist(),
        dimension=DIMENSION,
    )


@app.post("/embed/batch", response_model=EmbedBatchResponse)
async def embed_batch(request: EmbedBatchRequest):
    """複数テキストの Embedding を一括生成する."""
    if _model is None:
        raise HTTPException(status_code=503, detail="Model not loaded")

    prefix = "クエリ: " if request.is_query else "文章: "
    prefixed_texts = [f"{prefix}{t}" for t in request.texts]

    embeddings = _model.encode(
        prefixed_texts,
        normalize_embeddings=True,
        show_progress_bar=False,
    )

    return EmbedBatchResponse(
        embeddings=[e.tolist() for e in embeddings],
        dimension=DIMENSION,
        count=len(request.texts),
    )


def main():
    """Embedding サーバーを起動する."""
    parser = argparse.ArgumentParser(description="Embedding server for ruri-v3-310m")
    parser.add_argument("--port", type=int, default=8100, help="Port to run server on")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Host to bind to")
    args = parser.parse_args()

    app.state.port = args.port

    uvicorn.run(
        app,
        host=args.host,
        port=args.port,
        log_level="warning",
    )


if __name__ == "__main__":
    main()
