# NutStream Server

[NutPlayer](https://github.com/MixedNutsJP/NutPlayer) の「オンライン」で繋ぐ先になる、
**会員制の音楽ストリーミング サーバ**です。手元（NAS など）の音源フォルダを読み取り、
ログインした人にだけ配信します。

- 音源フォルダは**読み取り専用**で使います。ファイルを書き換えません
- 音声の送出は nginx に任せます（`X-Accel-Redirect`）。Range / 206 でシークでき、Python は音声のバイトに触れません
- アカウントは管理者が発行します。**認証なしで聴ける口はありません**

NutPlayer は**サーバが無くてもオフラインで使えます**。このサーバは「自宅のライブラリを外から聴きたい」
ときに建てるものです。

## 必要なもの

| | |
|---|---|
| Docker と Docker Compose v2 | `docker compose version` が通ること |
| 音源フォルダ | FLAC / MP3。フォルダ構成は自由（タグから読みます） |
| HTTPS で外から届く入口 | NutPlayer は **https のサーバにだけ**繋ぎます。下の「外から繋ぐ」を参照 |

## すぐ試す（同梱のサンプル曲）

```bash
git clone https://github.com/MixedNutsJP/NutStream-Server.git
cd NutStream-Server
cp .env.example .env
```

`.env` の3項目を埋めます。

```bash
MUSIC_DIR=./samples                      # まずは同梱のサンプル曲で試す
POSTGRES_PASSWORD=<openssl rand -hex 24 の出力>
JWT_SECRET=<openssl rand -hex 32 の出力>
```

```bash
docker compose up -d --build             # db → api（マイグレーション込み）→ nginx の順に上がる
docker compose exec api python -m app.cli scan                  # 音源を読み込む
docker compose exec api python -m app.cli account create alice \
  --permission music.read --permission music.admin              # パスワードは対話入力
curl http://127.0.0.1:8080/health                               # → {"status":"ok",...}
```

ここまでで `http://127.0.0.1:8080` にサーバが立ち、サンプル曲（[`samples/`](samples/README.md)・FLAC 24bit/48kHz 1 曲）が
配信できる状態になっています。NutPlayer から繋ぐには、
次の「外から繋ぐ」で HTTPS の入口を用意してください。

自分の音源に切り替えるときは、`.env` の `MUSIC_DIR` を音源フォルダの絶対パスに変えて
`docker compose up -d` → `scan` をやり直します。

## 外から繋ぐ（HTTPS）

このサーバ自体は HTTP（既定 `127.0.0.1:8080`）で待ち受けます。**TLS は前段で終端**してください。
前段は `X-Forwarded-Proto: https` を付けて `http://127.0.0.1:8080` へ転送するだけで足ります。

**Caddy の例**（証明書を自動で取得します）:

```caddyfile
music.example.com {
    reverse_proxy 127.0.0.1:8080
}
```

**Cloudflare Tunnel を使う場合**: Tunnel の転送先を `http://<このマシン>:8080` にします
（cloudflared をコンテナで動かすなら、`.env` の `HTTP_BIND` をそのコンテナから届くアドレスにします）。

> **Cloudflare の Bot 対策（Bot Fight Mode など）は有効にしないでください。**
> NutPlayer（Android の通信ライブラリ okhttp）の要求がボットと判定されて弾かれ、
> ログインも再生もできなくなります。

前段で**付けてはいけないもの**があります。NutPlayer の再生器（ExoPlayer）が音声を読めなくなります。

- `Cache-Control: no-store` などのキャッシュ禁止
- Referer / User-Agent による制限、独自ヘッダの要求、一定秒数での切断
- Range を無視して全体を返す設定（シークできなくなり、Windows 版は再生開始が大きく遅れます）

NutPlayer の設定画面で、接続先に `https://music.example.com`（`/api/v1` は付けない）を入れて、
発行したアカウントでログインします。

## アカウントを管理する

```bash
docker compose exec api python -m app.cli account create <ユーザ名> [--display-name 表示名]
docker compose exec api python -m app.cli account disable <ユーザ名>   # 停止
docker compose exec api python -m app.cli account enable  <ユーザ名>   # 再開
docker compose exec api python -m app.cli account list
```

- 既定の権限は `music.read`（聴くだけ）です。管理コンソールを使う人には `--permission music.admin` も付けます
- アクセストークンは自己完結型（JWT）なので、停止やパスワード変更が効くまで**最長 1 時間**かかります

### 管理コンソール

`http://127.0.0.1:8081/admin`（既定）で、アカウントの一覧・作成・停止・パスワード変更・削除と、
ライブラリの再スキャンができます。`music.admin` を持つアカウントでログインします。

- 管理コンソールは**公開用の入口（:8080）からは届きません**。専用ポート（既定 `127.0.0.1:8081`）だけで動きます
- LAN 内の別の端末から使うなら `.env` の `ADMIN_BIND` にこのマシンの LAN 側アドレスを入れます。
  **インターネットには出さないでください**

## 運用

| やりたいこと | コマンド |
|---|---|
| 音源の追加・削除を反映 | `docker compose exec api python -m app.cli scan`（差分だけ読み直す。管理コンソールの「再スキャン」でも可） |
| 定期的に反映 | ホストの cron などで上のコマンドを回す（例: 毎晩） |
| 低音質版を作る（任意） | `docker compose exec api python -m app.cli transcode --jobs 4` |
| ログを見る | `./logs/`（日付別。30 日で自動削除）か `docker compose logs -f api` |
| 更新 | `git pull && docker compose up -d --build`（マイグレーションは起動時に自動で当たる） |
| バックアップ | DB ボリューム `pgdata`（アカウントとライブラリの索引）。音源は読むだけなのでサーバ側に複製はありません |

**低音質版（任意）**: NutPlayer はモバイル回線などで `?quality=middle|low` を要求することがあります。
`transcode` で FLAC から mp3（320k / 256k）を事前に作っておくと、それを返します。
作っていなければ原音を返すので、**作らなくても動きます**。

## API

NutPlayer との契約は
[NutPlayer の `docs/04-api-design.md`](https://github.com/MixedNutsJP/NutPlayer/blob/main/docs/04-api-design.md)
です。このサーバはそれに合わせて実装しています。

| | 実装 |
|---|---|
| `POST /api/v1/auth/login` / `refresh` / `logout`、`GET /api/v1/auth/me` | あり |
| `GET /api/v1/sync`、`GET /api/v1/tracks/{id}` | あり |
| `GET /api/v1/cover/{album_id}` | あり |
| `GET /api/v1/stream/{track_id}`（Range / 206） | あり |
| `GET /api/v1/artists` / `albums` / `albums/{id}` / `search` | あり（任意の口） |
| `POST /api/v1/auth/exchange`（招待リンク） | なし（任意の口。アカウントは管理者が発行する運用） |
| `GET /api/v1/app/latest` / `download` | なし（NutPlayer は GitHub Releases で更新する） |
| `GET /health` | あり（監視用・認証不要） |

## 設計の要点

- **レイヤ**: `api → application → domain`、`infrastructure → domain`。ドメインは FastAPI / SQLAlchemy に依存しません。
  外部への依存は `domain/ports.py` の `Protocol` に置き、変換は `mappers/` に集めています
- **配信**: `/stream` は空のボディと `X-Accel-Redirect` を返し、nginx が音源を sendfile で送ります
- **差分スキャン**: `パス + サイズ + 更新時刻` が同じファイルは読み直しません。消えた曲は `sync` の `deleted_ids` で伝えます
- **album_id**: `md5(album_artist + "\x1f" + album)` の先頭 16 桁。連番ではないので、DB を作り直しても変わりません
- **アルバムアーティスト**: 末尾に括弧が 1 組だけある値（例: `ユニット名 (メンバー, …)`）は括弧を外して集約します
  （同じユニットが別々に並ばないように）。音源のタグは書き換えません
- **検索の正規化**: クライアントと完全に同じ 6 手順（NFKC は使いません。`μ's` や `☆` を潰さないため）
- **トークン**: アクセストークンは HS256 の JWT（1 時間）、リフレッシュトークンは DB に保存してローテーション
  （使い回しを検知したら同じ系列をまとめて失効）。ログイン失敗はユーザ名の有無を漏らさず、連続失敗は 429

## 開発

```bash
python3.12 -m venv .venv
./.venv/bin/pip install -e '.[dev]'
./.venv/bin/ruff check app tests
./.venv/bin/mypy --strict app tests
./.venv/bin/pytest
```

- 型は `mypy --strict` を通します。`typing.Any` は使いません。入出力は Pydantic です
- テストは DB を使いません。DB を使う確認は使い捨ての `postgres:16-alpine` コンテナで行ってください

## ライセンス

本体は **[PolyForm Noncommercial License 1.0.0](LICENSE)** です。
**ソースは公開していますが、OSI の定義によるオープンソースではありません**（利用分野で条件が分かれるため）。

| | |
|---|---|
| 個人の利用・学習・研究・趣味 | **無償** |
| 非営利団体・教育機関・公的研究機関の利用 | **無償** |
| 改変・再配布（非商用の範囲で） | **無償** |
| **商用利用** | **個別にライセンスを設定します。** 下記までご相談ください |

商用利用のご相談は **X (Twitter) の DM** へ: <https://x.com/tukasa_27>

依存しているライブラリ（FastAPI、SQLAlchemy、mutagen、Pillow など）と、Docker イメージに入る
ffmpeg・PostgreSQL・nginx は、それぞれの提供元のライセンスのままで、本ライセンスは及びません。

**楽曲は各自で用意してください。** 同梱のサンプル曲（`samples/`）は試運転のためのもので、
**ソフトウェアのライセンスは及びません**。扱いは [samples/README.md](samples/README.md) を見てください。
