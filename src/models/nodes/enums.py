"""グラフノードプロパティ用の列挙型."""

from enum import Enum


class SlideType(str, Enum):
    """スライドの種別."""

    TITLE = "タイトル"
    TOC = "目次"
    BODY = "本文"
    DIAGRAM = "図解"
    COMPARISON = "比較"
    FLOW = "フロー"
    HIERARCHY = "階層"
    MATRIX = "マトリクス"
    SUMMARY = "まとめ"
    OTHER = "その他"


class SlideRole(str, Enum):
    """プレゼンテーション構造におけるスライドの役割."""

    COVER = "表紙"
    TOC = "目次"
    INTRODUCTION = "導入"
    PROBLEM = "問題提起"
    SOLUTION = "解決策"
    DETAIL = "詳細"
    COMPARISON = "比較"
    CASE_STUDY = "事例"
    DATA = "データ"
    SUMMARY = "まとめ"
    CONCLUSION = "結論"
    APPENDIX = "付録"
    OTHER = "その他"


class SlideTone(str, Enum):
    """スライドのトーン."""

    EXPLANATORY = "説明的"
    PERSUASIVE = "説得的"
    REPORTING = "報告的"
    PROPOSAL = "提案的"
    WARNING = "警告的"
    NEUTRAL = "中立"


class FactType(str, Enum):
    """ファクトの種別."""

    NUMBER = "Number"
    DATE = "Date"
    PERSON = "Person"
    ORGANIZATION = "Organization"
    KPI = "KPI"
    METRIC = "Metric"
    LOCATION = "Location"
    OTHER = "Other"


class ActionStatus(str, Enum):
    """アクションのステータス."""

    NOT_STARTED = "未着手"
    IN_PROGRESS = "進行中"
    COMPLETED = "完了"
    ON_HOLD = "保留"
    UNKNOWN = "不明"


class ActionPriority(str, Enum):
    """アクションの優先度."""

    HIGH = "高"
    MEDIUM = "中"
    LOW = "低"
    UNKNOWN = "不明"


class SourceType(str, Enum):
    """インサイトのソース種別."""

    GRAPH = "グラフ"
    TABLE = "表"
    DIAGRAM = "図解"
    TEXT = "テキスト"


class LayoutType(str, Enum):
    """スライドのレイアウト種別."""

    SINGLE_COLUMN = "単一カラム"
    TWO_COLUMN = "2カラム"
    THREE_COLUMN = "3カラム"
    GRID = "グリッド"
    FLOW_DIAGRAM = "フロー図"
    RADIAL = "放射状"
    PYRAMID = "ピラミッド"
    MATRIX = "マトリクス"
    FREE_FORM = "自由配置"


class InformationFlow(str, Enum):
    """情報フローの種別."""

    SEQUENTIAL = "順次伝達型"
    COMPARISON = "比較対照型"
    HIERARCHICAL = "階層展開型"
    RADIAL = "中心放射型"
    CONVERGENT = "収束集約型"
    CAUSAL = "因果連鎖型"
    CATEGORICAL = "分類整理型"
    TEMPORAL = "時系列型"
    CYCLIC = "循環型"
    COMPLEX = "複合型"


class Position(str, Enum):
    """スライド上の位置."""

    TOP_LEFT = "左上"
    TOP_CENTER = "上中央"
    TOP_RIGHT = "右上"
    CENTER_LEFT = "左中央"
    CENTER = "中央"
    CENTER_RIGHT = "右中央"
    BOTTOM_LEFT = "左下"
    BOTTOM_CENTER = "下中央"
    BOTTOM_RIGHT = "右下"


class ObjectType(str, Enum):
    """オブジェクトの種別."""

    TEXTBOX = "テキストボックス"
    SHAPE = "図形"
    ARROW = "矢印"
    LINE = "線"
    IMAGE = "画像"
    ICON = "アイコン"
    TABLE = "表"
    CHART = "グラフ"
    OTHER = "その他"


class ObjectLabel(str, Enum):
    """Object ノードの追加ラベル."""

    TEXTBOX = "TextBox"
    SHAPE = "Shape"
    ARROW = "Arrow"
    LINE = "Line"
    IMAGE = "Image"
    ICON = "Icon"
    TABLE = "Table"
    CHART = "Chart"
    OTHER = "Other"


class Confidence(str, Enum):
    """信頼度レベル."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class GroupType(str, Enum):
    """グループの種別."""

    FLOW_STEP = "フローステップ群"
    COMPARISON_CARD = "比較カード群"
    HIERARCHY = "階層構造"
    LABEL_CONTENT_PAIR = "ラベル+内容ペア"
    ICON_TEXT_PAIR = "アイコン+テキストペア"
    HEADER_AREA = "ヘッダー領域"
    FOOTER_AREA = "フッター領域"
    CONTENT_AREA = "コンテンツ領域"
    SIDEBAR_AREA = "サイドバー領域"
    ENCLOSED_BLOCK = "囲みブロック"
    MATRIX_CELL = "マトリクスセル群"
    CYCLIC_STEP = "循環ステップ群"
    FREE_FORM = "自由配置グループ"
    OTHER = "その他"


class GroupingBasis(str, Enum):
    """グルーピングの根拠."""

    PROXIMITY = "近接"
    SIMILARITY = "類似"
    ENCLOSURE = "囲み"
    CONNECTION = "接続"
    SEMANTIC = "意味的一貫性"
    LAYOUT = "レイアウト整列"


class InternalLayout(str, Enum):
    """グループ内部のレイアウト."""

    HORIZONTAL = "横並び（左→右）"
    VERTICAL = "縦並び（上→下）"
    GRID = "グリッド"
    FLOW = "フロー"
    RADIAL = "放射状"
    STACKED = "積み上げ"
    FREE_FORM = "自由配置"
    SINGLE = "単一要素"
