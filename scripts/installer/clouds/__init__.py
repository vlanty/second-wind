"""Clouds the installer can deploy to. A module's class has TITLE and:

preflight(); settings_done(), settings(); prepare_base(); secrets.has/put/read; images_done(),
deliver_images(); deploy(); bot_url(); first_sync_done(), first_sync().
Every action is safe to repeat. A platform may name the steps it takes (`STEPS`), say that its bot polls
Telegram instead of receiving a webhook (`POLLING`), and give the words that tell a person how to continue
after a stop (`RESUME`) and what to do when it is over (`DONE`).
"""

from .gcp import GCP
from .vps import VPS

CLOUDS = {"gcp": GCP, "vps": VPS}
