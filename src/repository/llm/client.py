"""サービスルーティング対応のLiteLLMバックエンド（LMStudio/OpenRouter/OpenAI）.

このモジュールは、専門化された操作モジュールを合成するファサードを提供します。
コードベースをよりクリーンで保守しやすくするための設計です。
"""

from __future__ import annotations

from typing import Any, Optional

from ...config import LLMSettings, get_settings
from .backend import LiteLLMBackend
from .cache import LLMCache
from .specialized import SpecializedInvokes


class LLMClient:
    """LiteLLM経由でLLMと対話するためのクライアント.

    このクラスは専門化された操作モジュールを合成するファサードとして機能します:
    - LiteLLMBackend: サービス解決とLiteLLM呼び出し
    - LLMCache: TTL付きLRUキャッシュによるレスポンスキャッシング
    - SpecializedInvokes: Cypher生成、回答生成、アダプティブ生成の専門呼び出しメソッド
    """

    def __init__(
        self,
        settings: LLMSettings | None = None,
        cache_size: int | None = None,
        cache_ttl: int | None = None,
    ) -> None:
        """LLMクライアントを初期化する。"""
        if settings is None:
            settings = get_settings().llm
        self._settings = settings
        self._backend = LiteLLMBackend(settings)
        self._default_temperature = settings.default_temperature
        self._default_max_tokens = settings.default_max_tokens

        # キャッシュを初期化
        self._cache = LLMCache(
            cache_size=cache_size or settings.cache_size,
            cache_ttl=cache_ttl or settings.cache_ttl_seconds,
        )

        # 専門呼び出しモジュールを初期化
        self._specialized = SpecializedInvokes(self._invoke_without_cache, settings=settings)

    @property
    def model(self) -> str:
        """モデル名を取得する。"""
        return self._settings.model

    @property
    def service(self) -> str:
        """解決されたバックエンドサービスを取得する。"""
        return self._backend.service.value

    def _get_completion_params(self) -> dict[str, Any]:
        """プロバイダーに基づいたLiteLLM補完パラメータを取得する。"""
        return self._backend.completion_params_dict()

    def _invoke_without_cache(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        **kwargs: Any,
    ) -> str:
        """キャッシュなしでLLMを呼び出す（専門呼び出しモジュールが内部的に使用）。"""
        resolved_temperature = (
            self._default_temperature if temperature is None else temperature
        )
        resolved_max_tokens = self._default_max_tokens if max_tokens is None else max_tokens
        messages = []

        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})

        messages.append({"role": "user", "content": prompt})

        return self._backend.invoke(
            messages=messages,
            temperature=resolved_temperature,
            max_tokens=resolved_max_tokens,
            **kwargs,
        )

    def invoke(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        **kwargs: Any,
    ) -> str:
        """LLMからレスポンスを生成する。"""
        resolved_temperature = (
            self._default_temperature if temperature is None else temperature
        )
        resolved_max_tokens = self._default_max_tokens if max_tokens is None else max_tokens
        messages = []

        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})

        messages.append({"role": "user", "content": prompt})

        # キャッシュを確認
        cache_key = self._cache.hash_messages(
            messages, self._settings.model, resolved_temperature, resolved_max_tokens
        )
        cached = self._cache.get_from_cache(cache_key)
        if cached is not None:
            return cached

        # バックエンドを呼び出して結果をキャッシュ
        response = self._backend.invoke(
            messages=messages,
            temperature=resolved_temperature,
            max_tokens=resolved_max_tokens,
            **kwargs,
        )
        self._cache.store_in_cache(cache_key, response)
        return response

    # キャッシュ管理メソッド（LLMCacheに委譲）
    def clear_cache(self) -> None:
        """キャッシュされたLLMレスポンスをすべてクリアする。"""
        return self._cache.clear_cache()

    def get_cache_stats(self) -> dict[str, int | float]:
        """キャッシュの統計情報を取得する。"""
        return self._cache.get_cache_stats()

    # 専門呼び出しメソッド（SpecializedInvokesに委譲）
    def invoke_cypher(
        self,
        question: str,
        schema_context: str,
    ) -> str:
        """自然言語の質問からCypherクエリを生成する。"""
        return self._specialized.invoke_cypher(question, schema_context)

    def invoke_answer(
        self,
        question: str,
        query_results: list[dict[str, Any]],
        search_path: str,
    ) -> str:
        """クエリ結果から自然言語の回答を生成する。"""
        return self._specialized.invoke_answer(question, query_results, search_path)

    def invoke_adaptive_answer(
        self,
        question: str,
        vector_results: list[dict[str, Any]],
        comprehensive_context: list[dict[str, Any]],
    ) -> str:
        """包括的なグラフコンテキストをフィルタリングして回答を生成する。"""
        return self._specialized.invoke_adaptive_answer(
            question,
            vector_results,
            comprehensive_context,
        )
