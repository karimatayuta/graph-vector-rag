"""埋め込みモジュールのテスト."""

import pytest


class TestEmbeddingClient:
    """EmbeddingClient のテスト."""

    @pytest.fixture
    def client(self):
        """埋め込みクライアントを生成する (遅延初期化)."""
        from src.repository.embedding.client import EmbeddingClient
        return EmbeddingClient()

    def test_シングルトンパターンを満たす(self, client):
        """EmbeddingClientがシングルトンパターンを使用することを確認する。

        シングルトンは、モデルサイズが約1.2GBであり、複数のインスタンスを
        読み込むとメモリを消費してしまうために必要です。
        """
        from src.repository.embedding.client import EmbeddingClient
        client2 = EmbeddingClient()
        assert client is client2

    def test_次元プロパティが正しい(self, client):
        """次元プロパティを確認する。

        ベクトル次元は、類似性検索が正しく機能するように
        Neo4jベクトルインデックス設定と一致する必要があります。
        """
        assert client.dimension == 768

    def test_モデル名が正しい(self, client):
        """モデル名定数を確認する。

        モデル名を検証することで再現性を確保し、
        埋め込み戦略のドキュメントとして機能します。
        """
        assert client.MODEL_NAME == "cl-nagoya/ruri-v3-310m"

    @pytest.mark.slow
    def test_埋め込み生成はベクトルを返す(self, client):
        """embedが正しい次元のベクトルを返すことを確認する。

        この統合テストは、実際のモデルがエンドツーエンドで
        機能することを検証します。
        注意: このテストは初回実行時にモデルのダウンロード（約1.2GB）が必要です。
        """
        text = "テスト文章"
        embedding = client.embed(text)

        assert isinstance(embedding, list)
        assert len(embedding) == 768
        assert all(isinstance(x, float) for x in embedding)

    @pytest.mark.slow
    def test_文書埋め込み生成はベクトルを返す(self, client):
        """embed_documentが正しい次元のベクトルを返すことを確認する。

        ドキュメントは、ストレージと検索パターンそれぞれに最適化するために、
        クエリとは異なる埋め込みプロンプトを使用します。
        """
        text = "これはドキュメントのテキストです"
        embedding = client.embed_document(text)

        assert isinstance(embedding, list)
        assert len(embedding) == 768
        assert all(isinstance(x, float) for x in embedding)

    @pytest.mark.slow
    def test_一括埋め込み生成で複数ベクトルを返す(self, client):
        """一括埋め込みを確認する。

        バッチ処理は、一括データロード時の複数ドキュメントの
        効率的な取り込みに必要です。
        """
        texts = ["テスト1", "テスト2", "テスト3"]
        embeddings = client.embed_batch(texts)

        assert len(embeddings) == 3
        for emb in embeddings:
            assert len(emb) == 768

    @pytest.mark.slow
    def test_プレフィックス違いで埋め込みが変わる(self, client):
        """クエリとドキュメントのプレフィックスが異なる埋め込みを生成することを確認する。

        異なる埋め込みを使用することで、クエリ-ドキュメントの類似性パターンに
        最適化し、検索品質を向上させます。
        """
        text = "同じテキスト"
        query_emb = client.embed(text)
        doc_emb = client.embed_document(text)

        # プレフィックスが異なるため、結果も異なるはず
        assert query_emb != doc_emb


class TestEmbeddingConfig:
    """埋め込み設定のテスト."""

    def test_埋め込み設定のデフォルトが正しい(self):
        """デフォルトの埋め込み設定を確認する。

        デフォルト値により、推奨される日本語埋め込みモデルで
        システムがすぐに動作するようになります。
        """
        from src.config import EmbeddingSettings

        settings = EmbeddingSettings()
        assert settings.model_name == "cl-nagoya/ruri-v3-310m"
        assert settings.dimension == 768
