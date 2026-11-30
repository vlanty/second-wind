"""Clouds the installer can deploy to. A module's class has TITLE and:

preflight(); settings_done(), settings(); prepare_base(); secrets.has/put/read; images_done(),
deliver_images(); deploy(); bot_url(); first_sync_done(), first_sync().
Every action is safe to repeat.
"""

from .gcp import GCP

CLOUDS = {"gcp": GCP}
