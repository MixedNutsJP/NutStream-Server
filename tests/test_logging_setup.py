"""ロギング構成: 日付別ファイル生成と 30日クリーン。"""

from __future__ import annotations

import logging
from datetime import date
from pathlib import Path

from app.logging_setup import clean_old_logs, setup_logging


def test_clean_old_logs_prunes_by_filename_date(tmp_path: Path) -> None:
    (tmp_path / "nutstream_2000-01-01.log").write_text("old")
    (tmp_path / "nutstream_error_2000-01-01.log").write_text("old")
    (tmp_path / "nutstream_2999-12-31.log").write_text("future")  # 未来日＝残る
    (tmp_path / "cleanup.log").write_text("keep")                 # 対象外パターン

    removed = clean_old_logs(tmp_path, retention_days=30)

    assert removed == 2
    assert not (tmp_path / "nutstream_2000-01-01.log").exists()
    assert not (tmp_path / "nutstream_error_2000-01-01.log").exists()
    assert (tmp_path / "nutstream_2999-12-31.log").exists()
    assert (tmp_path / "cleanup.log").exists()


def test_clean_old_logs_missing_dir_returns_zero(tmp_path: Path) -> None:
    assert clean_old_logs(tmp_path / "nope", retention_days=30) == 0


def test_setup_logging_creates_dated_file(tmp_path: Path) -> None:
    setup_logging(tmp_path, retention_days=30, level="INFO")
    logging.getLogger("app").info("hello")
    logging.getLogger("uvicorn.access").info("access line")

    info_file = tmp_path / f"nutstream_{date.today().isoformat()}.log"
    assert info_file.exists(), "日付別ログファイルが生成されるはず"
    content = info_file.read_text(encoding="utf-8")
    assert "hello" in content and "access line" in content  # root と uvicorn.access の両方が届く

    # tmp_path が消えた後に他テストがログしないよう、ここで付けたファイルハンドラを全ロガーから外す。
    for name in ("", "uvicorn", "uvicorn.access", "uvicorn.error"):
        logger = logging.getLogger(name)
        for handler in list(logger.handlers):
            if isinstance(handler, logging.FileHandler) and str(tmp_path) in handler.baseFilename:
                handler.close()
                logger.removeHandler(handler)
