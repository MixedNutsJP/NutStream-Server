"""ロギング構成（日付別ファイル + 30日ローテーション）。

`create_app()` から一度だけ `setup_logging()` を呼ぶ（個別モジュールで basicConfig しない）。
日付別ファイル `nutstream_YYYY-MM-DD.log` / `nutstream_error_YYYY-MM-DD.log` を `log_dir` に出力しつつ
stdout も併存させる（`docker logs` を維持）。`clean_old_logs()` は保持日数を超える日付別ファイルを削除する。

ファイルハンドラは `_DailyFileHandler`：**書き込み時に日付が変わっていれば翌日のファイルへ切り替える**
（真夜中ロールオーバー）。長時間 起動しっぱなしのコンテナでも 1 ファイル 1 日を保つ。切り替え時に
`clean_old_logs()` も走らせ、常駐でも保持日数を超えた古いファイルを掃除する。

uvicorn のアクセス/エラーログは `uvicorn` / `uvicorn.access` / `uvicorn.error` ロガーが持ち、
既定で root へ伝播しない（`propagate=False`）。そのためファイルハンドラは root に加えてこれらにも直接付ける
（付けないとファイルが空のままになる）。stdout 側は uvicorn 自身のハンドラが担うため二重にしない。
"""

from __future__ import annotations

import json
import logging
import re
import sys
from datetime import date, timedelta
from pathlib import Path

_DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")
_FMT = logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")

# uvicorn がファイルにも書くべきロガー（アクセスログ＝リクエスト記録を含む）。
_UVICORN_LOGGERS = ("uvicorn", "uvicorn.access", "uvicorn.error")

# アプリ イベント（誰が何をしたか）を JSON 1行/レコードで出力するロガー。
_EVENTS_LOGGER = "nutstream.events"


class _JsonFormatter(logging.Formatter):
    """イベントを JSON Lines で整形する。`nutstream_event` 属性の構造化フィールドを展開する。"""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "message": record.getMessage(),
        }
        event = getattr(record, "nutstream_event", None)
        if isinstance(event, dict):
            payload.update(event)
        return json.dumps(payload, ensure_ascii=False)

# setup_logging が付けた (logger, handler) を追跡し、再構成時に取り除く（多重登録防止・冪等）。
_own: list[tuple[logging.Logger, logging.Handler]] = []


def clean_old_logs(log_dir: Path, retention_days: int) -> int:
    """`retention_days` を超える日付別ログ（`nutstream_*.log` / `events_*.jsonl`）を削除し件数を返す。

    旧拡張子 `events_*.json`（JSON Lines を .json で書いていた時期）も掃除対象に含める。
    """
    if not log_dir.exists():
        return 0
    cutoff = date.today() - timedelta(days=retention_days)
    removed = 0
    for pattern in ("nutstream_*.log", "events_*.jsonl", "events_*.json"):
        for path in log_dir.glob(pattern):
            match = _DATE_RE.search(path.name)
            if match is None:
                continue
            try:
                stamped = date.fromisoformat(match.group(1))
            except ValueError:
                continue
            if stamped < cutoff:
                try:
                    path.unlink()
                    removed += 1
                except OSError:
                    pass
    return removed


def _attach(logger: logging.Logger, handler: logging.Handler) -> None:
    logger.addHandler(handler)
    _own.append((logger, handler))


class _DailyFileHandler(logging.FileHandler):
    """日付別ファイルに書き、書き込み時に日付が変われば翌日のファイルへ切り替える。

    ファイル名は `{prefix}{YYYY-MM-DD}{suffix}`。切り替え時に `clean_old_logs()` を呼び、
    常駐コンテナでも保持日数を超えた古いファイルを掃除する（起動しっぱなしでも 1 ファイル 1 日）。
    """

    def __init__(
        self, log_dir: Path, prefix: str, suffix: str, level: int, retention_days: int
    ) -> None:
        self._dir = log_dir
        self._prefix = prefix
        self._suffix = suffix
        self._retention_days = retention_days
        self._current = date.today()
        super().__init__(self._path_for(self._current), encoding="utf-8", delay=True)
        self.setLevel(level)

    def _path_for(self, day: date) -> Path:
        return self._dir / f"{self._prefix}{day.isoformat()}{self._suffix}"

    def emit(self, record: logging.LogRecord) -> None:
        today = date.today()
        if today != self._current:
            self._current = today
            self.close()  # stream を閉じ None にする（次の emit で新パスを開く）
            self.baseFilename = str(self._path_for(today).absolute())
            clean_old_logs(self._dir, self._retention_days)
        super().emit(record)


def _file_handler(
    log_dir: Path, prefix: str, suffix: str, level: int, retention_days: int
) -> _DailyFileHandler:
    handler = _DailyFileHandler(log_dir, prefix, suffix, level, retention_days)
    handler.setFormatter(_FMT)
    return handler


def setup_logging(log_dir: Path, retention_days: int, level: str = "INFO") -> None:
    """root + uvicorn ロガーを stdout + 日付別ファイルで構成する（冪等）。

    `log_dir` を作成できない環境（テスト等）では stdout のみにフォールバックし、例外を投げない。
    """
    for logger, handler in _own:
        logger.removeHandler(handler)
        handler.close()
    _own.clear()

    numeric_level = logging.getLevelNamesMapping().get(level.upper(), logging.INFO)
    root = logging.getLogger()
    root.setLevel(numeric_level)

    stream = logging.StreamHandler(sys.stdout)
    stream.setFormatter(_FMT)
    stream.setLevel(numeric_level)
    _attach(root, stream)

    try:
        log_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        logging.getLogger(__name__).warning(
            "log_dir を作成できません: %s（stdout のみで継続）", log_dir
        )
        return

    info_file = _file_handler(log_dir, "nutstream_", ".log", numeric_level, retention_days)
    error_file = _file_handler(log_dir, "nutstream_error_", ".log", logging.ERROR, retention_days)
    _attach(root, info_file)
    _attach(root, error_file)

    # uvicorn のアクセス/エラーは propagate=False。ファイルハンドラを直接付ける（stdout は uvicorn 側）。
    for name in _UVICORN_LOGGERS:
        uv = logging.getLogger(name)
        _attach(uv, info_file)
        _attach(uv, error_file)

    # イベントログ: JSON Lines は events_*.jsonl、可読テキストは propagate で root へ。
    events_json = _DailyFileHandler(log_dir, "events_", ".jsonl", numeric_level, retention_days)
    events_json.setFormatter(_JsonFormatter())
    _attach(logging.getLogger(_EVENTS_LOGGER), events_json)

    clean_old_logs(log_dir, retention_days)
