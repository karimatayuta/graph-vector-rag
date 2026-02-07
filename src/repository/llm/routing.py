"""LLMクライアント向けサービスルーティングユーティリティ."""

from __future__ import annotations

import re
from .contracts import LLMService


_PREFIXED_API_BASE_RE = re.compile(
    r"^(?P<service>[a-zA-Z0-9_-]+)\+(?P<url>https?://.+)$"
)

_SERVICE_ALIASES: dict[str, LLMService] = {
    "lmstudio": LLMService.LMSTUDIO,
    "lm_studio": LLMService.LMSTUDIO,
    "openrouter": LLMService.OPENROUTER,
    "open_router": LLMService.OPENROUTER,
    "openai": LLMService.OPENAI,
}


def normalize_service(value: str) -> LLMService:
    """サービスエイリアスを正規の列挙値に正規化する。

    Args:
        value: サービス名またはエイリアス。

    Returns:
        LLMService: 正規化されたサービス列挙値。

    Raises:
        ValueError: サポートされていないサービスが指定された場合。
    """
    key = value.strip().lower()
    if key not in _SERVICE_ALIASES:
        raise ValueError(
            f"Unsupported LLM service: {value}. "
            "Use one of: lmstudio, openrouter, openai."
        )
    return _SERVICE_ALIASES[key]


def parse_prefixed_api_base(api_base: str) -> tuple[LLMService | None, str]:
    """'<service>+<url>'形式のAPIベース構文を解析する。

    Args:
        api_base: APIベースURL（オプションでサービスプレフィックス付き）。

    Returns:
        tuple[LLMService | None, str]: (解決されたサービス, クリーンなURL) のタプル。
            サービスプレフィックスがない場合は None を返す。
    """
    raw_base = api_base.strip()
    match = _PREFIXED_API_BASE_RE.match(raw_base)
    if not match:
        return None, raw_base

    service = normalize_service(match.group("service"))
    return service, match.group("url")


def strip_model_prefix(model: str, prefixes: tuple[str, ...]) -> str:
    """モデル名から既知のプロバイダープレフィックスを削除する。

    Args:
        model: モデル名。
        prefixes: 削除するプレフィックスのタプル。

    Returns:
        str: プレフィックスが削除された正規化されたモデル名。
    """
    normalized = model.strip()
    for prefix in prefixes:
        if normalized.startswith(prefix):
            return normalized[len(prefix) :]
    return normalized
