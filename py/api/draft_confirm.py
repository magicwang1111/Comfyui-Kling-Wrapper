"""Claim each explicit confirmation once across local ComfyUI workers."""
import re
import sqlite3
from contextlib import closing
from pathlib import Path


def claim(directory, confirmation):
    if not re.fullmatch(r"[a-f0-9]{32}", confirmation):
        raise ValueError("请点击确认转正按钮，每份正片独立计费")
    with closing(sqlite3.connect(Path(directory) / "kling_draft_confirm.sqlite3")) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS used (token TEXT PRIMARY KEY)")
        if not db.execute("INSERT OR IGNORE INTO used VALUES (?)", (confirmation,)).rowcount:
            raise ValueError("本次转正确认已使用，请先查询历史任务，避免重复扣费")
