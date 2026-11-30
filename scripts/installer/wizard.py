"""The order of the installation. What each step does in a particular cloud is the cloud module's job."""

from __future__ import annotations

import secrets
from functools import partial

from . import core, telegram
from .clouds import CLOUDS
from .models import MODELS

BOT_TOKEN, CHAT_ID, WEBHOOK_SECRET = "telegram_bot_token", "telegram_chat_id", "telegram_webhook_secret"


def choose_modules(ui: core.UI) -> tuple[str, str]:
    cloud = ui.choose("Where should the bot run?", [(k, m.TITLE) for k, m in CLOUDS.items()], next(iter(CLOUDS)))
    model = ui.choose("Which AI model answers?", [(k, m.TITLE) for k, m in MODELS.items()], next(iter(MODELS)))
    return cloud, model


def secret_specs(model, sources: list, ui: core.UI, http) -> list[core.SecretSpec]:
    """Every secret of an installation, in the order they are asked."""
    def chat_id(store) -> str:
        return telegram.find_chat(store.read(BOT_TOKEN), ui, http, code=secrets.token_hex(8))

    keys = [core.SecretSpec(m.SECRET, m.HELP, check=partial(m.check_key, http=http)) for m in [model, *sources]]
    return [*keys,
            core.SecretSpec(BOT_TOKEN, telegram.HELP, check=lambda value: telegram.check_token(value, http)),
            core.SecretSpec(CHAT_ID, telegram.CHAT_HELP, obtain=chat_id),
            core.SecretSpec(WEBHOOK_SECRET, "", generate=lambda: secrets.token_urlsafe(32))]


def connect_telegram(cloud, ui: core.UI, http) -> None:
    telegram.set_webhook(cloud.secrets.read(BOT_TOKEN), cloud.bot_url(),
                         cloud.secrets.read(WEBHOOK_SECRET), http)
    ui.say("✔ Telegram now delivers messages to the bot")


def build_steps(cloud, model, sources: list, ui: core.UI, http=core.http) -> list[core.Step]:
    specs = secret_specs(model, sources, ui, http)

    def keys() -> None:
        for spec in specs:
            core.collect_secret(ui, cloud.secrets, spec)

    def connected() -> bool:
        return telegram.webhook_url(cloud.secrets.read(BOT_TOKEN), http) == f"{cloud.bot_url()}/webhook"

    def never() -> bool:          # safe to repeat: changes nothing when there is nothing to change
        return False

    return [
        core.Step("settings", "Settings", cloud.settings_done, cloud.settings),
        core.Step("base", "Base: services, image storage, places for the keys", never, cloud.prepare_base),
        core.Step("keys", "Keys", lambda: all(cloud.secrets.has(s.name) for s in specs), keys),
        core.Step("images", "Ready program images", cloud.images_done, cloud.deliver_images),
        core.Step("deploy", "Create and start everything", never, cloud.deploy),
        core.Step("webhook", "Connect Telegram", connected, lambda: connect_telegram(cloud, ui, http)),
        core.Step("first_sync", "First data load", cloud.first_sync_done, cloud.first_sync),
    ]
