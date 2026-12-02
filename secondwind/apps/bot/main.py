import asyncio
import hmac
import logging
import os
import sys
import traceback
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, Response
from telegram import Update
from telegram.error import Conflict, InvalidToken
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, MessageHandler, filters

from secondwind.adapters.platform import for_env
from secondwind.apps.bot import log_safety
from secondwind.apps.bot.alerts import AlertRunner, disk_free_fraction
from secondwind.apps.bot.config import BotConfig
from secondwind.apps.bot.handlers import COMMAND_HANDLERS, _clears_pending, cmd_start, on_button, on_text, setup_menu

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
# httpx logs every request URL at INFO, and Telegram URLs contain the bot token.
logging.getLogger("httpx").setLevel(logging.WARNING)
# Safety net for everything else: strip secrets from every log line and traceback.
log_safety.install()
sys.excepthook = lambda *exc: sys.stderr.write(log_safety.redact("".join(traceback.format_exception(*exc))))
logger = logging.getLogger(__name__)

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
# Telegram sends this value in X-Telegram-Bot-Api-Secret-Token on every webhook call (set by
# `scripts/setup.py webhook`). Without it anyone who finds the URL could post fake updates.
WEBHOOK_SECRET = os.environ.get("TELEGRAM_WEBHOOK_SECRET", "").strip()
SECRET_HEADER = "X-Telegram-Bot-Api-Secret-Token"

tg = Application.builder().token(BOT_TOKEN).build()


_polling = False        # BOT_MODE=polling: Telegram's messages are fetched here, /webhook is closed


async def startup():
    global _polling
    config = BotConfig.from_env(os.environ)   # a bad setting stops the start here, with the variable's name
    # VPS: the bot may start before the first collector run; bring the database up to date first.
    await asyncio.to_thread(for_env(os.environ).prepare)
    try:
        await tg.initialize()
    except InvalidToken:
        # python-telegram-bot puts the full token into this error; never let it reach the logs.
        logger.error("Telegram rejected the bot token: check the latest version of secret telegram_bot_token")
        raise RuntimeError("invalid Telegram bot token") from None
    _polling = config.bot_mode == "polling"
    if _polling:
        await _start_polling()
    if config.platform == "vps":
        try:
            _start_alerts(config)
        except Exception as e:  # noqa: BLE001 - the bot works without its own messages
            logger.error("could not start the owner alerts: %s", type(e).__name__)
    # The menu takes several Telegram calls; register it in the background so that the bot
    # accepts messages right away (cold start).
    _spawn(_register_menu())


async def _start_polling() -> None:
    """Messages come from Telegram's getUpdates: no domain, no HTTPS, nothing open to the internet."""
    # Telegram refuses getUpdates while a webhook is set (for example, one left by an older install).
    # Messages that arrived while the bot was down are kept: they are answered when it is back.
    await tg.bot.delete_webhook(drop_pending_updates=False)
    await tg.start()
    assert tg.updater is not None           # an Application built with the default builder has one
    try:
        await tg.updater.start_polling(drop_pending_updates=False)
    except Conflict:
        logger.error("Telegram says another program is already fetching messages for this bot token: "
                     "stop the other copy of the bot (or the old webhook install) and start this one again")
        raise RuntimeError("another copy of this bot is running") from None


def _start_alerts(config: BotConfig) -> None:
    """Messages the bot sends by itself (sync problems, a full disk, night updates): see alerts.py."""
    if not (config.telegram_chat_id and config.owner_user_id):
        return
    platform = for_env(os.environ)
    runner = AlertRunner(
        bot=tg.bot, store=platform.state_store(), reader=lambda: platform.reader(config.owner_user_id),
        user_id=config.owner_user_id, chat_id=int(config.telegram_chat_id), sources=config.data_sources,
        notice_dir=Path(os.environ.get("STATE_DIR", "/state")), lang=config.bot_language or "en",
        disk_free=lambda: disk_free_fraction(os.environ.get("DATA_DIR", "/data")))
    _spawn(runner.run_forever())


_background: set[asyncio.Task] = set()   # keeps background tasks referenced until they finish


def _spawn(coro) -> None:
    _background.add(task := asyncio.create_task(coro))
    task.add_done_callback(_background.discard)


async def _register_menu():
    try:
        await setup_menu(tg.bot)
    except Exception as e:  # noqa: BLE001 - a menu failure must not take the bot down
        logger.error("could not register the command menu: %s", e)


async def shutdown() -> None:
    for task in list(_background):
        task.cancel()
    if _polling:
        if tg.updater is not None:
            await tg.updater.stop()
        await tg.stop()
        await tg.shutdown()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await startup()
    try:
        yield
    finally:
        await shutdown()


app = FastAPI(lifespan=lifespan)

tg.add_handler(CommandHandler("start", _clears_pending(cmd_start)))
for name, handler in COMMAND_HANDLERS.items():
    tg.add_handler(CommandHandler(name, handler))
tg.add_handler(CallbackQueryHandler(on_button, pattern=r"^(cmd|set|prof|goal|cmp|chart|more):"))
# New messages only: an edit of an old message is not a new question.
tg.add_handler(MessageHandler(filters.UpdateType.MESSAGE & filters.TEXT & ~filters.COMMAND, on_text))


def _from_telegram(request: Request) -> bool:
    """Fail closed: no configured secret means no update is accepted."""
    got = request.headers.get(SECRET_HEADER, "")
    return bool(WEBHOOK_SECRET) and hmac.compare_digest(got.encode(), WEBHOOK_SECRET.encode())


@app.post("/webhook")
async def webhook(request: Request):
    if _polling:
        return Response(status_code=404)    # messages are fetched, not delivered
    if not _from_telegram(request):
        logger.warning("webhook: rejected a request without a valid Telegram secret token")
        return Response(status_code=403)
    data = await request.json()
    update = Update.de_json(data, tg.bot)
    await tg.process_update(update)
    return {"ok": True}


@app.get("/health")
def health():
    return {"status": "ok"}
