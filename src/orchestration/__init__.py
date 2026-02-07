"""RAG パイプライン: 検索と回答生成."""

# 起動の遅延を避けるため遅延インポート（litellm, sentence_transformers）
# 必要に応じてサブモジュールから直接インポートしてください:
#   from src.orchestration.retriever import GraphRetriever
#   from src.orchestration.path_tracer import PathTracer, SearchPath, TraversalStep
#   from src.orchestration.answer_generator import AnswerGenerator

__all__ = [
    "GraphRetriever",
    "PathTracer",
    "SearchPath",
    "TraversalStep",
    "AnswerGenerator",
]


def __getattr__(name: str):
    """サブモジュールの遅延インポート."""
    if name == "GraphRetriever":
        from .retriever import GraphRetriever
        return GraphRetriever
    elif name in ("PathTracer", "SearchPath", "TraversalStep"):
        from . import path_tracer
        return getattr(path_tracer, name)
    elif name == "AnswerGenerator":
        from .answer_generator import AnswerGenerator
        return AnswerGenerator
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
