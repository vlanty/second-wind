"""The order of the installation. What each step does in a particular cloud is the cloud module's job."""

from __future__ import annotations

import secrets
from functools import partial
from pathlib import Path

from . import core, telegram
from .clouds import CLOUDS
from .models import MODELS

BOT_TOKEN, CHAT_ID, WEBHOOK_SECRET = "telegram_bot_token", "telegram_chat_id", "telegram_webhook_secret"
AVATAR = Path(__file__).resolve().parents[2] / "docs" / "avatar-telegram.jpg"
SECOND_MODEL_GUIDE = "https://github.com/vlanty/second-wind/blob/main/docs/second-model.md"
LATER = "later"


def choose_cloud(ui: core.UI) -> str:
    return ui.choose("Where should the bot run?", [(k, m.TITLE) for k, m in CLOUDS.items()], next(iter(CLOUDS)))


def choose_models(ui: core.UI) -> list[str]:
    """The AI models of a new installation, the one that answers first."""
    first = ui.choose("Which AI model answers?", [(k, m.TITLE) for k, m in MODELS.items()], next(iter(MODELS)))
    others = [(k, f"add {m.TITLE} now") for k, m in MODELS.items() if k != first]
    second = ui.choose("A second model? You need its API key too.", [(LATER, "not now, I can add it later"), *others],
                       LATER)
    if second == LATER:
        ui.say(f"To add a second model later, see {SECOND_MODEL_GUIDE}")
        return [first]
    ui.say(f"{MODELS[first].TITLE} answers (the first one). The second key is stored too; switching between "
           "them in the bot is still in development.")
    return [first, second]


def secret_specs(vendors: list[str], sources: list, ui: core.UI, http, polling: bool = False,
                 keyless=()) -> list[core.SecretSpec]:
    """Every secret of an installation, in the order they are asked. A bot that polls Telegram needs no webhook
    secret; a model the platform reaches without a key (`keyless`, e.g. Gemini in Google Cloud) needs none."""
    def chat_id(store) -> str:
        return telegram.find_chat(store.read(BOT_TOKEN), ui, http, code=secrets.token_hex(8))

    modules = [*(MODELS[v] for v in vendors if v not in keyless), *sources]
    keys = [core.SecretSpec(m.SECRET, m.HELP, check=partial(m.check_key, http=http), guide=m.GUIDE) for m in modules]
    return [*keys,
            core.SecretSpec(BOT_TOKEN, telegram.HELP, check=lambda value: telegram.check_token(value, http),
                            guide=telegram.GUIDE),
            core.SecretSpec(CHAT_ID, telegram.CHAT_HELP, obtain=chat_id, guide=telegram.GUIDE),
            *([] if polling else [core.SecretSpec(WEBHOOK_SECRET, "", generate=lambda: secrets.token_urlsafe(32))])]


def connect_telegram(cloud, ui: core.UI, http) -> None:
    telegram.set_webhook(cloud.secrets.read(BOT_TOKEN), cloud.bot_url(),
                         cloud.secrets.read(WEBHOOK_SECRET), http)
    ui.say("✔ Telegram now delivers messages to the bot")


def has_picture(cloud, http) -> bool:
    try:
        return telegram.has_photo(cloud.secrets.read(BOT_TOKEN), http)
    except (core.Abort, core.NetworkError):
        return False


def set_picture(cloud, ui: core.UI, http) -> None:
    """Gives a bot without a picture Vita's; a chosen picture is never replaced. Only decoration:
    a failure is reported and the installation goes on."""
    try:
        token = cloud.secrets.read(BOT_TOKEN)
        if not telegram.has_photo(token, http):
            telegram.set_photo(token, AVATAR.read_bytes(), http)
            ui.say("✔ the bot has Vita's picture")
    except (core.Abort, core.NetworkError, OSError) as e:
        ui.say(f"The picture was not set ({e}). You can upload docs/avatar.png in @BotFather → Edit Botpic.")


def build_steps(cloud, sources: list, ui: core.UI, http=core.http) -> list[core.Step]:
    def specs() -> list[core.SecretSpec]:      # the models are known only once the settings exist
        return secret_specs(cloud.llm_vendors(), sources, ui, http, polling=getattr(cloud, "POLLING", False) is True,
                            keyless=tuple(getattr(cloud, "KEYLESS_MODELS", ())))

    def keys() -> None:
        for spec in specs():
            core.collect_secret(ui, cloud.secrets, spec)

    def connected() -> bool:
        return telegram.webhook_url(cloud.secrets.read(BOT_TOKEN), http) == f"{cloud.bot_url()}/webhook"

    def never() -> bool:          # safe to repeat: changes nothing when there is nothing to change
        return False

    # The methods are looked up when a step runs: a platform without a step does not need to have them.
    steps = [
        core.Step("settings", "Settings", lambda: cloud.settings_done(),
                  lambda: cloud.settings(partial(choose_models, ui))),
        core.Step("base", "Base: services, image storage, places for the keys", never, lambda: cloud.prepare_base()),
        core.Step("keys", "Keys", lambda: all(cloud.secrets.has(s.name) for s in specs()), keys),
        core.Step("images", "Ready program images", lambda: cloud.images_done(), lambda: cloud.deliver_images()),
        core.Step("deploy", "Create and start everything", never, lambda: cloud.deploy()),
        core.Step("webhook", "Connect Telegram", connected, lambda: connect_telegram(cloud, ui, http)),
        core.Step("avatar", "Bot picture", lambda: has_picture(cloud, http),
                  lambda: set_picture(cloud, ui, http)),
        core.Step("first_sync", "First data load", lambda: cloud.first_sync_done(), lambda: cloud.first_sync()),
    ]
    # A platform may do only some of them (a server install starts its programs outside the installer).
    only = getattr(cloud, "STEPS", None)
    if not isinstance(only, (tuple, list, set, frozenset)):
        return steps
    return [step for step in steps if step.name in only]
