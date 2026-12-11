"""イベントログ: JSON Lines(events_*.jsonl) と 可読テキスト(nutstream_*.log) の両出力。"""

from __future__ import annotations

import json
import logging
from datetime import date, timedelta
from pathlib import Path

from app import events
from app.logging_setup import _DailyFileHandler, setup_logging


def _teardown(tmp_path: Path) -> None:
    for name in ("", "uvicorn", "uvicorn.access", "uvicorn.error", "nutstream.events"):
        logger = logging.getLogger(name)
        for handler in list(logger.handlers):
            if isinstance(handler, logging.FileHandler) and str(tmp_path) in handler.baseFilename:
                handler.close()
                logger.removeHandler(handler)


def test_event_writes_json_and_text(tmp_path: Path) -> None:
    setup_logging(tmp_path, retention_days=30, level="INFO")
    try:
        events.play("alice", 1, "Test Song", "flac", "origin")
        events.admin_account("alice", "account_password", "bob")

        today = date.today().isoformat()
        json_lines = (tmp_path / f"events_{today}.jsonl").read_text(encoding="utf-8").splitlines()
        records = [json.loads(line) for line in json_lines]
        actions = {r["action"] for r in records}
        assert {"play", "account_password"} <= actions

        play = next(r for r in records if r["action"] == "play")
        assert play["username"] == "alice"
        assert play["track_id"] == 1
        assert play["title"] == "Test Song"

        # 可読テキストは propagate で通常ログにも出る。
        text = (tmp_path / f"nutstream_{today}.log").read_text(encoding="utf-8")
        assert "楽曲「Test Song」" in text
        assert "ユーザ alice が" in text
    finally:
        _teardown(tmp_path)


def test_daily_rollover_switches_file_when_date_changes(tmp_path: Path) -> None:
    """日付が変われば書き込み時に翌日のファイルへ切り替わる（真夜中ロールオーバー）。"""
    setup_logging(tmp_path, retention_days=30, level="INFO")
    try:
        events.play("alice", 1, "昨日の曲", "flac", "origin")

        # events ハンドラの内部日付を1日巻き戻す＝次の emit で「翌日」を検知させる。
        events_logger = logging.getLogger("nutstream.events")
        handler = next(
            h for h in events_logger.handlers
            if isinstance(h, _DailyFileHandler) and str(tmp_path) in h.baseFilename
        )
        handler._current = date.today() - timedelta(days=1)

        events.play("alice", 2, "今日の曲", "flac", "origin")

        today = date.today().isoformat()
        json_text = (tmp_path / f"events_{today}.jsonl").read_text(encoding="utf-8")
        assert "今日の曲" in json_text  # 切替後は today ファイルへ
    finally:
        _teardown(tmp_path)
