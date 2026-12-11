"""アプリケーション設定（pydantic-settings）。

環境変数を単一の型付き `Settings` に集約する。
マジックナンバーを散らさず、ここを唯一の設定源とする。
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    """環境変数から読み込む実行時設定。"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- DB（PostgreSQL・public スキーマ。既定値は同梱 docker-compose.yml の db サービス） ---
    postgres_host: str = "db"
    postgres_port: int = 5432
    postgres_db: str = "nutstream"
    postgres_user: str = "nutstream"
    postgres_password: SecretStr = SecretStr("")

    # --- DB 接続の堅牢性（: デッドロック対策）---
    # すべての DB 操作に上限を設け、ロック待ち/半死 TCP でも無限にハングしないようにする。
    # 値は libpq / server-side timeout に反映（keepalive で死活検知）。
    db_connect_timeout_seconds: int = 5             # TCP 接続確立の上限
    db_statement_timeout_ms: int = 15000            # 1文の実行上限（全クエリ<1s なので誤爆しない）
    db_lock_timeout_ms: int = 5000                  # ロック取得待ちの上限
    db_pool_timeout_seconds: int = 10               # プール枯渇時にコネクションを待つ上限
    db_pool_recycle_seconds: int = 1800             # この秒数を超えた接続は再作成（stale 回避）

    # --- 認証・トークン ---
    jwt_secret: SecretStr = Field(default=SecretStr(""), description="HS256 署名鍵。本番では必須")
    jwt_algorithm: str = "HS256"
    access_token_ttl_seconds: int = 3600            # 契約 §2.1: アクセストークン 1時間
    refresh_token_ttl_days: int = 90                # 契約 §2.1: リフレッシュ 90日
    access_token_prefix: str = ""                   # opaque 合意により接頭辞なし
    refresh_token_prefix: str = "npr_"              # 不透明ランダムの接頭辞

    # --- ログイン レート制限（契約 §2.2） ---
    login_rate_window_minutes: int = 15
    login_rate_max_fails: int = 10

    # --- ライブラリ / スキャン ---
    # コンテナ内の音源フォルダ（読み取り専用でマウントする）
    music_root: Path = Path("/music")
    cover_cache_dir: Path = Path("/var/cache/nutstream/covers")
    xaccel_location_prefix: str = "/_music/"        # nginx internal location

    # --- 音質 variant（事前生成 mp3） ---
    variant_cache_dir: Path = Path("/var/cache/nutstream/variants")  # {quality}/<rel_path→.mp3>
    xaccel_variants_prefix: str = "/_variants/"     # nginx internal location（variant 用）
    variant_middle_kbps: int = 320                  # quality=middle
    variant_low_kbps: int = 256                     # quality=low

    # --- API ---
    api_prefix: str = "/api/v1"                     # 契約: プレフィックス

    # --- ロギング（日付別ファイル + 30日ローテーション） ---
    log_dir: Path = Path("/app/logs")               # コンテナ内。host ./logs をマウント
    log_retention_days: int = 30                    # これを超える日付のログを削除
    log_level: str = "INFO"

    @property
    def sqlalchemy_url(self) -> URL:
        """SQLAlchemy 用 DSN（psycopg3）。パスワードは URL.create でエスケープされる。"""
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """プロセス内で一度だけ構築する設定シングルトン。"""
    return Settings()
