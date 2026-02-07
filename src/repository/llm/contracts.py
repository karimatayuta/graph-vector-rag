"""リポジトリ層のLLMクライアントのコアコントラクト。"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Any, Literal, TypedDict


ChatRole = Literal["system", "user", "assistant", "tool"]


class ChatMessage(TypedDict):
    """Completion API用の最小限のチャットメッセージ形式。

    Attributes:
        role: メッセージの送信者ロール（system/user/assistant/tool）。
        content: メッセージの本文内容。
    """

    role: ChatRole
    content: str


class LLMService(str, Enum):
    """サポートされるLLMサービスのルーティング先。

    Attributes:
        LMSTUDIO: LMStudioローカルサーバー。
        OPENROUTER: OpenRouterクラウドサービス。
        OPENAI: OpenAI公式API。
    """

    LMSTUDIO = "lmstudio"
    OPENROUTER = "openrouter"
    OPENAI = "openai"


@dataclass(frozen=True)
class CompletionParams:
    """解決されたLiteLLM補完パラメータ。

    Attributes:
        model: モデル名（プロバイダープレフィックスを含む場合あり）。
        api_base: APIベースURL（オプション）。
        api_key: APIキー。
    """

    model: str
    api_base: str | None
    api_key: str


class LLMBackend(ABC):
    """バックエンドに依存しないLLMクライアントのコントラクト。

    この抽象基底クラスは、異なるLLMプロバイダー（LMStudio、OpenRouter、OpenAI等）
    に対する統一インターフェースを定義します。
    """

    @property
    @abstractmethod
    def service(self) -> LLMService:
        """解決されたサービスターゲットを取得する。

        Returns:
            LLMService: 解決されたLLMサービス。
        """

    @property
    @abstractmethod
    def model(self) -> str:
        """設定されたモデル名を取得する。

        Returns:
            str: モデル名。
        """

    @abstractmethod
    def completion_params(self) -> CompletionParams:
        """プロバイダー固有の補完パラメータを解決する。

        Returns:
            CompletionParams: 補完実行に必要なパラメータ。
        """

    @abstractmethod
    def invoke(
        self,
        messages: list[ChatMessage],
        temperature: float = 0.7,
        max_tokens: int = 2048,
        **kwargs: Any,
    ) -> str:
        """選択されたバックエンドで補完を実行する。

        Args:
            messages: チャットメッセージのリスト。
            temperature: サンプリング温度（0.0〜1.0）。
            max_tokens: 生成する最大トークン数。
            **kwargs: プロバイダー固有の追加パラメータ。

        Returns:
            str: 生成されたテキストレスポンス。
        """
