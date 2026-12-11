# NutStream Server API（FastAPI + uvicorn）
# TLS は前段で終端する。背後は平文 HTTP で uvicorn を --proxy-headers 起動し、
# 前段が付ける X-Forwarded-Proto を信頼する（同梱 nginx が透過する）。
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# 音質 variant の事前生成（CLI transcode）で使う ffmpeg を導入する。
RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg \
 && rm -rf /var/lib/apt/lists/*

# 依存解決 + パッケージ導入（psycopg[binary]/Pillow は manylinux wheel を利用、apt 追加不要）
COPY pyproject.toml ./
COPY app ./app
RUN pip install --no-cache-dir .

# マイグレーション実行資材（`alembic upgrade head` を同コンテナで実行）
COPY alembic.ini ./
COPY alembic ./alembic

EXPOSE 8000

# /health（認証不要）で死活監視
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import sys,urllib.request; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health').status==200 else 1)"

# X-Forwarded-* を信頼する（同梱 nginx からのみ到達する。ポートは外部公開しない）
CMD ["uvicorn", "app.api.app:app", "--host", "0.0.0.0", "--port", "8000", \
     "--proxy-headers", "--forwarded-allow-ips=*"]
