"""LLMクライアント向けLiteLLMバックエンド実装."""

from __future__ import annotations

from typing import Any

import litellm
from litellm import completion

from ...config import LLMSettings
from .contracts import ChatMessage, CompletionParams, LLMBackend, LLMService
from .routing import parse_prefixed_api_base, normalize_service, strip_model_prefix


class LiteLLMBackend(LLMBackend):
    """LiteLLM経由で設定されたサービスにルーティングする統一バックエンドクライアント.

    このクラスは、LMStudio、OpenRouter、OpenAIなどの複数のLLMプロバイダーに対して
    統一されたインターフェースを提供します。サービスエイリアスの正規化、
    モデルプレフィックスの処理、プロバイダー固有のパラメータ解決を行います。
    """

    def __init__(self, settings: LLMSettings) -> None:
        """LiteLLMバックエンドを初期化する。

        Args:
            settings: LLM設定を含む設定オブジェクト。
        """
        self._settings = settings
        self._service, self._api_base = self._resolve_service()

        # ローカル/OpenAI互換API向けの既存のグローバルLiteLLM動作を維持
        litellm.drop_params = True
        litellm.suppress_debug_info = True

    @property
    def service(self) -> LLMService:
        """解決されたターゲットサービスを取得する。

        Returns:
            LLMService: 解決されたLLMサービス。
        """
        return self._service

    @property
    def model(self) -> str:
        """設定されたモデル名を取得する。

        Returns:
            str: モデル名。
        """
        return self._settings.model

    def _resolve_service(self) -> tuple[LLMService, str]:
        """LLM_SERVICEからサービスを解決する（オプションのapi_baseプレフィックスチェック付き）。

        Returns:
            tuple[LLMService, str]: (解決されたサービス, クリーンなAPIベースURL) のタプル。

        Raises:
            ValueError: LLM_SERVICEとAPI_BASEプレフィックスが競合する場合。
        """
        prefix_service, clean_api_base = parse_prefixed_api_base(self._settings.api_base)

        configured = normalize_service(getattr(self._settings, "service", "lmstudio"))
        if prefix_service is not None and prefix_service != configured:
            raise ValueError(
                "LLM_SERVICE and LLM_API_BASE prefix conflict: "
                f"service={configured.value}, prefix={prefix_service.value}"
            )

        return configured, clean_api_base

    def completion_params(self) -> CompletionParams:
        """選択されたバックエンド用のLiteLLM補完パラメータを解決する。

        Returns:
            CompletionParams: 補完実行に必要なパラメータ。
        """
        model = self._settings.model.strip()
        api_key = self._settings.api_key.strip() or "not-needed"

        if self._service == LLMService.OPENROUTER:
            if not model.startswith("openrouter/"):
                model = f"openrouter/{strip_model_prefix(model, ('openrouter/',))}"
            return CompletionParams(model=model, api_base=None, api_key=api_key)

        if self._service == LLMService.LMSTUDIO:
            normalized = strip_model_prefix(
                model,
                ("lm_studio/", "lmstudio/", "openai/"),
            )
            return CompletionParams(
                model=f"openai/{normalized}",
                api_base=self._api_base,
                api_key=api_key,
            )

        # 汎用OpenAI/OpenAI互換エンドポイント
        if self._api_base and "openai.com" not in self._api_base and not model.startswith("openai/"):
            model = f"openai/{strip_model_prefix(model, ('openai/',))}"

        return CompletionParams(model=model, api_base=self._api_base, api_key=api_key)

    def completion_params_dict(self) -> dict[str, Any]:
        """後方互換性のための辞書形式のパラメータ。

        Returns:
            dict[str, Any]: model、api_base、api_keyを含む辞書。
        """
        params = self.completion_params()
        return {
            "model": params.model,
            "api_base": params.api_base,
            "api_key": params.api_key,
        }

    def invoke(
        self,
        messages: list[ChatMessage],
        temperature: float = 0.7,
        max_tokens: int = 2048,
        **kwargs: Any,
    ) -> str:
        """LiteLLM経由でチャット補完を実行する。

        Args:
            messages: チャットメッセージのリスト。
            temperature: サンプリング温度（0.0〜1.0）。
            max_tokens: 生成する最大トークン数。
            **kwargs: LiteLLMに渡される追加パラメータ。

        Returns:
            str: 生成されたテキストレスポンス。
        """
        params = self.completion_params()
        response = completion(
            model=params.model,
            messages=messages,
            api_base=params.api_base,
            api_key=params.api_key,
            temperature=temperature,
            max_tokens=max_tokens,
            **kwargs,
        )
        return response.choices[0].message.content or ""
