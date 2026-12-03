"""The bot's own messages to its owner on a VPS: problems (core/alerts.py) and the result of a
night update, which the updater leaves as a note in the shared state folder.

What was already reported is kept in the owner's settings (`alerts`; for the updater's note
`update_notice`, its id), so a restart of the bot does not repeat it. The notes are mounted read-only:
the bot never changes the folder the root updater writes. Telegram or the database failing never stops the loop."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import shutil
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from secondwind.core import alerts
from secondwind.core.i18n import t
from secondwind.core.versions import valid_version

logger = logging.getLogger(__name__)

NOTICE_KINDS = {"updated": "alert.update.done", "rolled_back": "alert.update.rolled_back"}
START_DELAY = 60          # seconds: let the bot finish starting first
INTERVAL = 3600           # seconds between checks


def disk_free_fraction(path: str) -> float | None:
    try:
        usage = shutil.disk_usage(path)
    except OSError:
        return None
    return usage.free / usage.total if usage.total else None


class AlertRunner:
    def __init__(self, *, bot, store, reader: Callable, user_id: str, chat_id: int, sources: list[str],
                 notice_dir: Path, lang: str, disk_free: Callable[[], float | None]) -> None:
        self.bot, self.store, self.reader = bot, store, reader
        self.user_id, self.chat_id, self.sources = user_id, chat_id, sources
        self.notice_dir, self.lang, self.disk_free = Path(notice_dir), lang, disk_free
        self._sent: dict[str, str] | None = None        # loaded from the owner's settings on the first check
        self._last_notice: str | None = None            # id of the last update note passed on (settings)

    async def run_forever(self) -> None:
        await asyncio.sleep(START_DELAY)
        while True:
            try:
                await self.tick(datetime.now(timezone.utc))
            except Exception as e:  # noqa: BLE001 - one bad check must not end the loop
                logger.error("alert check failed: %s", type(e).__name__)
            await asyncio.sleep(INTERVAL)

    async def tick(self, now: datetime) -> None:
        await self._notice()
        await self._problems(now)

    # ── problems ──
    def _status(self) -> tuple[list[dict], bool]:
        try:
            return self.reader().get_source_status(), True
        except Exception as e:  # noqa: BLE001 - "the database does not answer" is itself the finding
            logger.warning("alerts: could not read the sync status: %s", type(e).__name__)
            return [], False

    def _load_sent(self) -> dict[str, str]:
        try:
            stored = self.store.get_user(self.user_id).get("settings", {}).get("alerts", {})
        except Exception as e:  # noqa: BLE001
            logger.warning("alerts: could not read what was reported: %s", type(e).__name__)
            return {}
        return {k: v for k, v in stored.items() if isinstance(k, str) and isinstance(v, str)}

    async def _problems(self, now: datetime) -> None:
        if self._sent is None:
            self._sent = await asyncio.to_thread(self._load_sent)
        rows, db_ok = await asyncio.to_thread(self._status)
        result = alerts.check(rows, self.sources, now=now, disk_free=self.disk_free(), db_ok=db_ok,
                              sent=self._sent, lang=self.lang)
        sent = result.sent
        for alert in result.alerts:
            try:
                await self.bot.send_message(chat_id=self.chat_id, text=alert.text)
            except Exception as e:  # noqa: BLE001 - not reported means it is tried again next time
                logger.error("alerts: could not send %s: %s", alert.kind, type(e).__name__)
                if alert.kind in self._sent:
                    sent[alert.kind] = self._sent[alert.kind]
                else:
                    sent.pop(alert.kind, None)
        if sent != self._sent:
            self._sent = sent
            try:
                await asyncio.to_thread(self.store.update_settings, self.user_id, {"alerts": sent})
            except Exception as e:  # noqa: BLE001 - kept in memory until the store answers
                logger.warning("alerts: could not store what was reported: %s", type(e).__name__)

    # ── the updater's note ──
    def _seen_notice(self) -> str | None:
        if self._last_notice is None:
            try:
                stored = self.store.get_user(self.user_id).get("settings", {}).get("update_notice")
            except Exception as e:  # noqa: BLE001
                logger.warning("alerts: could not read which update note was passed on: %s", type(e).__name__)
                return None
            self._last_notice = stored if isinstance(stored, str) else ""
        return self._last_notice

    async def _notice(self) -> None:
        path = self.notice_dir / "notice.json"
        try:
            raw = path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return
        except OSError as e:
            logger.warning("alerts: could not read the update note: %s", type(e).__name__)
            return
        try:
            note = json.loads(raw)
        except ValueError:
            note = None
        # An older updater wrote no id: the text itself tells one note from the next.
        given = note.get("id") if isinstance(note, dict) else None
        note_id = given if isinstance(given, str) and given else hashlib.sha256(raw.encode()).hexdigest()
        seen = await asyncio.to_thread(self._seen_notice)
        if seen is None or note_id == seen:
            return
        kind = note.get("kind") if isinstance(note, dict) else None
        key = NOTICE_KINDS.get(kind) if isinstance(kind, str) else None
        if key and isinstance(note, dict) and valid_version(note.get("version")):
            try:
                await self.bot.send_message(chat_id=self.chat_id, text=t(self.lang, key, version=note["version"]))
            except Exception as e:  # noqa: BLE001 - not remembered, so it is tried again next time
                logger.error("alerts: could not send the update note: %s", type(e).__name__)
                return
        else:
            logger.warning("alerts: ignored an update note that could not be understood")
        self._last_notice = note_id
        try:
            await asyncio.to_thread(self.store.update_settings, self.user_id, {"update_notice": note_id})
        except Exception as e:  # noqa: BLE001 - kept in memory until the store answers
            logger.warning("alerts: could not store which update note was passed on: %s", type(e).__name__)
