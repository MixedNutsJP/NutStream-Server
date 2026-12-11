"""NutStream Server — NutPlayer 向けの会員制 音楽ストリーミング サーバ。

レイヤ構成（依存は常に内向き）:
    api → application → domain,  infrastructure → domain
ドメイン層は FastAPI/SQLAlchemy/Pydantic に依存しない（README の「設計」節）。
"""

__version__ = "1.0.0"
